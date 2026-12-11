from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Count, F, Window
from django.db.models.functions import RowNumber
from django.db import transaction
from django.http import JsonResponse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from accounts.models import Follow, LANG_CHOICES
from django.contrib.auth.models import User
from django.conf import settings
from PIL import Image, UnidentifiedImageError
from core.services import translate_text
from .models import Post, Comment, PostLike, PostImageAttachment, PostMediaAttachment


MAX_ATTACHMENTS_PER_POST = 3
COMMENT_MAX_LENGTH = 500

MEDIA_RULES = {
    'image': {
        'extensions': {'jpg', 'jpeg', 'png', 'gif'},
        'mime_types': {'image/jpeg', 'image/png', 'image/gif'},
        'max_size': getattr(settings, 'POST_IMAGE_MAX_SIZE', 10 * 1024 * 1024),
    },
    'video': {
        'extensions': {'mp4'},
        'mime_types': {'video/mp4', 'application/mp4'},
        'max_size': getattr(settings, 'POST_VIDEO_MAX_SIZE', 50 * 1024 * 1024),
    },
    'audio': {
        'extensions': {'mp3', 'wav'},
        'mime_types': {'audio/mpeg', 'audio/mp3', 'audio/wav', 'audio/x-wav', 'audio/wave'},
        'max_size': getattr(settings, 'POST_AUDIO_MAX_SIZE', 20 * 1024 * 1024),
    },
}


def _peek_file(uploaded_file, size=32):
    current_pos = uploaded_file.tell()
    uploaded_file.seek(0)
    data = uploaded_file.read(size)
    uploaded_file.seek(current_pos)
    return data


def _is_valid_image(uploaded_file):
    try:
        current_pos = uploaded_file.tell()
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as img:
            img.verify()
        return True
    except (UnidentifiedImageError, OSError, ValueError):
        return False
    finally:
        uploaded_file.seek(current_pos if 'current_pos' in locals() else 0)


def _is_valid_mp4(uploaded_file):
    header = _peek_file(uploaded_file, size=16)
    return len(header) >= 12 and header[4:8] == b'ftyp'


def _is_valid_mp3(uploaded_file):
    header = _peek_file(uploaded_file, size=4)
    return header.startswith(b'ID3') or (len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0)


def _is_valid_wav(uploaded_file):
    header = _peek_file(uploaded_file, size=12)
    return len(header) >= 12 and header[0:4] == b'RIFF' and header[8:12] == b'WAVE'


EXT_VALIDATORS = {
    'jpg': _is_valid_image,
    'jpeg': _is_valid_image,
    'png': _is_valid_image,
    'gif': _is_valid_image,
    'mp4': _is_valid_mp4,
    'mp3': _is_valid_mp3,
    'wav': _is_valid_wav,
}

LANG_NAMES = dict(LANG_CHOICES)
SUPPORTED_TRANSLATE_CODES = ['en', 'zh', 'es', 'ja', 'fr', 'ko', 'th']


def _normalize_language_codes(raw_codes):
    # Keep only supported language codes and preserve selection order.
    valid = {code for code, _ in LANG_CHOICES}
    normalized = []
    for code in raw_codes:
        clean = (code or '').strip().lower()
        if clean in valid and clean not in normalized:
            normalized.append(clean)
    return normalized


def _language_names_for_post(post):
    # Convert stored language codes to display labels for the UI.
    names = []
    for code in post.language_codes():
        names.append(LANG_NAMES.get(code, code))
    return names or ['Unknown']


def _post_has_language_q(code):
    # Post.language is CSV (e.g. "en,ja"), so we match full token boundaries.
    return (
        Q(language=code)
        | Q(language__startswith=f'{code},')
        | Q(language__contains=f',{code},')
        | Q(language__endswith=f',{code}')
    )


def _translation_menu_langs(user):
    # Build the same translation language menu shape used in chat.
    codes = user.profile.learning_langs_list()
    user_learning_lang = LANG_NAMES.get(codes[0], codes[0] if codes else 'en') if codes else 'English'
    native_code = (getattr(user.profile, 'native_lang', '') or 'en').strip()
    user_native_lang = LANG_NAMES.get(native_code, native_code if native_code else 'en')
    excluded_langs = {user_learning_lang, user_native_lang}
    supported_translate_langs = [
        LANG_NAMES[code] for code in SUPPORTED_TRANSLATE_CODES
        if code in LANG_NAMES and LANG_NAMES[code] not in excluded_langs
    ]
    return user_learning_lang, user_native_lang, supported_translate_langs


def _safe_next_url(request, candidate, fallback):
    # Prevent open redirects when honoring a user-provided "next" URL.
    if candidate and url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return fallback


def _validate_uploaded_media(uploaded_file):
    name = (uploaded_file.name or '').strip()
    ext = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
    content_type = (getattr(uploaded_file, 'content_type', '') or '').lower()
    validator = EXT_VALIDATORS.get(ext)

    if not validator:
        return None, f'Unsupported file format: {name}.'

    for media_type, rule in MEDIA_RULES.items():
        if ext not in rule['extensions']:
            continue

        if not content_type or content_type not in rule['mime_types']:
            return None, f'Invalid content type for {name}.'

        if uploaded_file.size > rule['max_size']:
            return None, f'{name} exceeds the upload size limit.'

        if not validator(uploaded_file):
            return None, f'File content does not match {ext} format: {name}.'

        uploaded_file.seek(0)
        return media_type, None

    return None, f'Unsupported file format: {name}.'


@login_required
def feed(request):
    q = request.GET.get('q', '').strip()
    section = request.GET.get('section', 'global').strip()
    if section not in {'global', 'following'}:
        section = 'global'

    raw_langs = request.GET.getlist('langs')
    # Legacy fallback: keep supporting old single-language URLs.
    if not raw_langs:
        legacy_lang = (request.GET.get('lang', '') or '').strip()
        raw_langs = [legacy_lang] if legacy_lang else []
    selected_langs = _normalize_language_codes(raw_langs)

    posts_global = Post.objects.select_related('author', 'author__profile').annotate(
        comment_count=Count('comments')
    ).prefetch_related(
        'likes',
        'image_attachments',
        'media_attachments',
    ).order_by('-created_at', '-id')

    if section == 'following':
        following_ids = Follow.objects.filter(follower=request.user).values_list('following_id', flat=True)
        posts = posts_global.filter(author_id__in=following_ids)
    else:
        posts = posts_global

    if selected_langs:
        lang_q = Q()
        for code in selected_langs:
            lang_q |= _post_has_language_q(code)
        posts = posts.filter(lang_q)

    # Search by post text, username, or display nickname.
    if q:
        posts = posts.filter(
            Q(content__icontains=q)
            | Q(author__username__icontains=q)
            | Q(author__profile__nickname__icontains=q)
        )

    posts = list(posts[:50])
    post_ids = [post.id for post in posts]
    preview_map = {post_id: [] for post_id in post_ids}
    if post_ids:
        # Fetch only the first 2 comments per post for feed previews.
        preview_comments = Comment.objects.select_related('author', 'author__profile').filter(
            post_id__in=post_ids
        ).annotate(
            row_num=Window(
                expression=RowNumber(),
                partition_by=[F('post_id')],
                order_by=F('created_at').desc(),
            )
        ).filter(
            row_num__lte=2
        ).order_by('post_id', '-created_at')
        for comment in preview_comments:
            preview_map[comment.post_id].append(comment)

    for post in posts:
        post.comment_count = int(getattr(post, 'comment_count', 0) or 0)
        post.preview_comments = preview_map.get(post.id, [])
        post.language_names = _language_names_for_post(post)

    liked_ids = set(PostLike.objects.filter(user=request.user).values_list('post_id', flat=True))
    user_learning_lang, user_native_lang, supported_translate_langs = _translation_menu_langs(request.user)

    return render(request, 'community/feed.html', {
        'posts': posts,
        'liked_ids': liked_ids,
        'query': q,
        'section': section,
        'lang_filters': selected_langs,
        'community_language_choices': LANG_CHOICES,
        'user_learning_lang': user_learning_lang,
        'user_native_lang': user_native_lang,
        'supported_translate_langs': supported_translate_langs,
    })


@login_required
def post_comments(request, post_id):
    # Load comments lazily for "More comments" in the feed.
    get_object_or_404(Post, pk=post_id)
    try:
        offset = int(request.GET.get('offset', '0'))
    except (TypeError, ValueError):
        offset = 0
    offset = max(offset, 0)

    comments = Comment.objects.select_related('author', 'author__profile').filter(
        post_id=post_id
    ).order_by('-created_at')[offset:]

    results = []
    for comment in comments:
        author_profile = getattr(comment.author, 'profile', None)
        display_name = (
            author_profile.display_name()
            if author_profile else comment.author.username
        )
        avatar_url = author_profile.avatar_url() if author_profile else ''
        results.append({
            'id': comment.id,
            'author_id': comment.author_id,
            'author_name': display_name,
            'author_avatar_url': avatar_url or '',
            'content': comment.content,
            'profile_url': reverse('user_profile', args=[comment.author_id]),
        })

    return JsonResponse({'ok': True, 'results': results})


@login_required
def search_suggestions(request):
    q = request.GET.get('q', '').strip()[:50]
    if len(q) < 1:
        return JsonResponse({'results': []})
    users = User.objects.exclude(pk=request.user.pk).filter(
        Q(username__icontains=q) | Q(profile__nickname__icontains=q)
    ).select_related('profile').distinct()[:10]
    results = [{'id': u.id, 'username': u.username, 'display_name': (u.profile.display_name() if getattr(u, 'profile', None) else u.username)} for u in users]
    return JsonResponse({'results': results})


@login_required
def post_detail(request, post_id):
    post = get_object_or_404(
        Post.objects.select_related('author', 'author__profile').prefetch_related('image_attachments', 'media_attachments'),
        pk=post_id,
    )
    post.language_names = _language_names_for_post(post)
    comments = post.comments.select_related('author', 'author__profile').all()
    liked = post.likes.filter(user=request.user).exists()
    if request.method == 'POST':
        content = request.POST.get('comment', '').strip()
        if len(content) > COMMENT_MAX_LENGTH:
            messages.error(request, f'Comments must be {COMMENT_MAX_LENGTH} characters or fewer.')
            return redirect('post_detail', post_id=post.id)
        if content:
            Comment.objects.create(post=post, author=request.user, content=content)
        return redirect('post_detail', post_id=post.id)
    user_learning_lang, user_native_lang, supported_translate_langs = _translation_menu_langs(request.user)
    return render(request, 'community/post_detail.html', {
        'post': post,
        'comments': comments,
        'liked': liked,
        'user_learning_lang': user_learning_lang,
        'user_native_lang': user_native_lang,
        'supported_translate_langs': supported_translate_langs,
    })


@login_required
def create_post(request):
    if request.method == 'POST':
        content = request.POST.get('content', '').strip()
        raw_languages = request.POST.getlist('languages')
        if not raw_languages:
            # Backward-compatibility with the previous single-select field.
            raw_languages = [request.POST.get('language', 'en')]
        languages = _normalize_language_codes(raw_languages)
        media_files = request.FILES.getlist('media_files')

        if not content:
            messages.error(request, 'Post content is required.')
            return redirect('feed')

        if not languages:
            messages.error(request, 'Select at least one language.')
            return redirect('feed')

        if len(media_files) > MAX_ATTACHMENTS_PER_POST:
            messages.error(request, f'You can upload up to {MAX_ATTACHMENTS_PER_POST} files per post.')
            return redirect('feed')

        validated_files = []
        for uploaded_file in media_files:
            media_type, error = _validate_uploaded_media(uploaded_file)
            if error:
                messages.error(request, error)
                return redirect('feed')
            validated_files.append((uploaded_file, media_type))

        saved_image_attachments = []
        saved_media_attachments = []
        try:
            with transaction.atomic():
                post = Post.objects.create(author=request.user, content=content, language=','.join(languages))
                for uploaded_file, media_type in validated_files:
                    if media_type == 'image':
                        attachment = PostImageAttachment.objects.create(
                            name=uploaded_file.name,
                            file=uploaded_file,
                        )
                        post.image_attachments.add(attachment)
                        saved_image_attachments.append(attachment)
                    else:
                        attachment = PostMediaAttachment.objects.create(
                            name=uploaded_file.name,
                            file=uploaded_file,
                            media_type=media_type,
                        )
                        post.media_attachments.add(attachment)
                        saved_media_attachments.append(attachment)
        except Exception:
            for attachment in saved_image_attachments:
                if attachment.file:
                    attachment.file.delete(save=False)
                attachment.delete()
            for attachment in saved_media_attachments:
                if attachment.file:
                    attachment.file.delete(save=False)
                attachment.delete()
            raise

        messages.success(request, 'Post created successfully.')
        return redirect('feed')
    return redirect('feed')


@login_required
@require_POST
def add_comment(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    content = request.POST.get('comment', '').strip()
    if len(content) > COMMENT_MAX_LENGTH:
        messages.error(request, f'Comments must be {COMMENT_MAX_LENGTH} characters or fewer.')
        fallback_url = reverse('feed')
        candidate = request.POST.get('next') or request.META.get('HTTP_REFERER', '')
        return redirect(_safe_next_url(request, candidate, fallback_url))
    if content:
        Comment.objects.create(post=post, author=request.user, content=content)
    fallback_url = reverse('feed')
    candidate = request.POST.get('next') or request.META.get('HTTP_REFERER', '')
    return redirect(_safe_next_url(request, candidate, fallback_url))


@login_required
@require_POST
def toggle_like(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    like = post.likes.filter(user=request.user).first()
    liked = False
    if like:
        like.delete()
    else:
        PostLike.objects.get_or_create(post=post, user=request.user)
        liked = True

    like_count = post.likes.count()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'ok': True,
            'post_id': post.id,
            'liked': liked,
            'like_count': like_count,
        })

    fallback_url = post.get_absolute_url()
    candidate = request.GET.get('next', '')
    return redirect(_safe_next_url(request, candidate, fallback_url))


@login_required
@require_POST
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id)
    if comment.author != request.user:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden()
    post_id = comment.post_id
    comment.delete()
    fallback_url = reverse('post_detail', args=[post_id])
    candidate = request.POST.get('next') or request.GET.get('next', '')
    return redirect(_safe_next_url(request, candidate, fallback_url))


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden()

    image_attachments = list(post.image_attachments.all())
    media_attachments = list(post.media_attachments.all())
    post.delete()

    for attachment in image_attachments:
        if attachment.posts.exists():
            continue
        if attachment.file:
            attachment.file.delete(save=False)
        attachment.delete()

    for attachment in media_attachments:
        if attachment.posts.exists():
            continue
        if attachment.file:
            attachment.file.delete(save=False)
        attachment.delete()

    messages.success(request, 'Post deleted.')
    return redirect('feed')

@login_required
def translate(request):
    """POST JSON: {text, target_lang?}. target_lang defaults to user's learning language. Returns {translated} or {error}."""
    import json
    try:
        body = json.loads(request.body) if request.body else {}
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    text = (body.get('text') or '').strip()
    target_lang = body.get('target_lang')
    if not target_lang:
        codes = request.user.profile.learning_langs_list()
        target_lang = LANG_NAMES.get(codes[0], codes[0] if codes else 'en') if codes else 'English'
    if not text:
        return JsonResponse({'error': 'Missing text'}, status=400)
    translated = translate_text(text, target_lang)
    if translated is None:
        return JsonResponse({'error': 'Translation failed. Check GEMINI_API_KEY in .env.'}, status=502)
    return JsonResponse({'translated': translated})
