from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.urls import reverse
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from PIL import Image, UnidentifiedImageError
from .models import (
    Profile,
    Follow,
    Notification,
    NotificationSetting,
    Attachment,
)
from .forms import (
    EditProfileForm,
    OnboardingProfileForm,
    RegisterForm,
    learning_lang_initial_from_stored,
)
from community.models import Post


ALLOWED_AVATAR_EXTENSIONS = {'jpg', 'jpeg', 'png', 'gif'}
MODEL_BACKEND = 'django.contrib.auth.backends.ModelBackend'


def _is_ajax(request):
    # Only XHR header — Accept: */* makes request.accepts('application/json') true for normal GETs.
    return request.headers.get('X-Requested-With') == 'XMLHttpRequest'


def _get_profile(user):
    profile, _ = Profile.objects.get_or_create(user=user)
    return profile


@login_required
def post_login_router(request):
    """After OAuth or email login: send incomplete profiles to onboarding, else main app."""
    prof = _get_profile(request.user)
    if not prof.is_complete():
        return redirect('onboarding')
    return redirect('w2w_main')


def _is_valid_image_file(uploaded_file):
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


def login_view(request):
    if request.user.is_authenticated:
        if _is_ajax(request):
            return JsonResponse({'success': True, 'redirect': reverse('post_login_router')})
        return redirect('post_login_router')
    # Email login lives on the landing page; keep POST for legacy AJAX clients only.
    if request.method == 'GET':
        return redirect('landing')
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user, backend=MODEL_BACKEND)
            if _is_ajax(request):
                return JsonResponse({'success': True, 'redirect': reverse('post_login_router')})
            return redirect('post_login_router')
        if _is_ajax(request):
            return JsonResponse({
                'success': False,
                'errors': {'__all__': ['Invalid username or password.']},
                'field_errors': {f: [e for e in form.errors.get(f, [])] for f in form.errors}
            }, status=400)
        messages.error(request, 'Invalid username or password.')
        return redirect('landing')
    return redirect('landing')


def register_view(request):
    if request.user.is_authenticated:
        if _is_ajax(request):
            return JsonResponse({'success': True, 'redirect': reverse('post_login_router')})
        return redirect('post_login_router')
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            Profile.objects.get_or_create(user=user, defaults={'nickname': user.username})
            NotificationSetting.objects.get_or_create(user=user)
            login(request, user, backend=MODEL_BACKEND)
            if _is_ajax(request):
                return JsonResponse({'success': True, 'redirect': reverse('post_login_router')})
            return redirect('post_login_router')
        if _is_ajax(request):
            return JsonResponse({
                'success': False,
                'errors': form.errors.get('__all__', []),
                'field_errors': {f: list(form.errors.get(f, [])) for f in form.errors}
            }, status=400)
        messages.error(request, 'Please fix the errors below.')
    else:
        form = RegisterForm()
    return render(request, 'accounts/register.html', {'form': form})


@require_http_methods(['GET', 'POST'])
def logout_view(request):
    if request.method == 'POST' and _is_ajax(request):
        logout(request)
        return JsonResponse({'success': True, 'redirect': '/'})
    logout(request)
    return redirect('landing')


@login_required
def profile(request):
    prof = _get_profile(request.user)
    follower_count = Follow.objects.filter(following=request.user).count()
    following_count = Follow.objects.filter(follower=request.user).count()
    user_posts = Post.objects.filter(author=request.user)[:20]
    return render(request, 'accounts/profile.html', {
        'profile': prof,
        'follower_count': follower_count,
        'following_count': following_count,
        'user_posts': user_posts,
    })


def _apply_profile_from_edit_form(user, prof, cd):
    """Persist User + Profile fields from EditProfileForm.cleaned_data (full form)."""
    user.first_name = cd['first_name'] or ''
    user.last_name = cd['last_name'] or ''
    user.email = cd['email'] or ''
    user.save()
    prof.nickname = cd['nickname']
    prof.bio = cd['bio'] or ''
    prof.profile_photo = cd['profile_photo'] or ''
    prof.native_lang = cd['native_lang']
    prof.learning_langs = cd['learning_langs'] or ''
    prof.language_level = cd['language_level']
    prof.user_birthday = cd['user_birthday']
    prof.nationality = cd['nationality'] or ''


def _apply_profile_from_onboarding_form(user, prof, cd):
    """Persist fields saved during first-time onboarding (minimal subset)."""
    user.email = cd['email'] or ''
    user.save()
    prof.nickname = cd['nickname']
    prof.native_lang = cd['native_lang']
    prof.learning_langs = cd['learning_langs'] or ''
    prof.language_level = cd['language_level']
    prof.save()


@login_required
def edit_profile(request):
    prof = _get_profile(request.user)
    if request.method == 'POST':
        form = EditProfileForm(request.user, request.POST)
        if not form.is_valid():
            if _is_ajax(request):
                return JsonResponse({
                    'success': False,
                    'errors': list(form.errors.get('__all__', [])),
                    'field_errors': {
                        f: list(form.errors.get(f, [])) for f in form.errors
                    },
                }, status=400)
            return render(request, 'accounts/edit_profile.html', {
                'form': form,
                'profile': prof,
            })

        cd = form.cleaned_data
        _apply_profile_from_edit_form(request.user, prof, cd)

        avatar_file = request.FILES.get('avatar')
        if avatar_file:
            ext = avatar_file.name.rsplit('.', 1)[-1].lower() if '.' in avatar_file.name else ''
            content_type = (avatar_file.content_type or '').lower()
            if (
                ext not in ALLOWED_AVATAR_EXTENSIONS
                or not content_type.startswith('image/')
                or not _is_valid_image_file(avatar_file)
            ):
                err = 'Avatar must be a valid image file (jpg, jpeg, png, gif).'
                messages.error(request, err)
                if _is_ajax(request):
                    return JsonResponse({
                        'success': False,
                        'errors': [err],
                        'field_errors': {'avatar': [err]},
                    }, status=400)
                return redirect('edit_profile')

            if prof.avatar:
                prof.avatar.file = avatar_file
                prof.avatar.name = avatar_file.name
                prof.avatar.attachment_type = Attachment.TYPE_IMAGE
                prof.avatar.used_in = 'profile'
                prof.avatar.save()
            else:
                att = Attachment.objects.create(
                    name=avatar_file.name,
                    file=avatar_file,
                    attachment_type=Attachment.TYPE_IMAGE,
                    used_in='profile'
                )
                prof.avatar = att
            prof.save()
        else:
            prof.save()

        prof.mark_onboarding_complete()

        if _is_ajax(request):
            return JsonResponse({
                'success': True,
                'redirect': '/profile/',
                'avatar_url': prof.avatar_url() or ''
            })
        return redirect('profile')

    form = EditProfileForm(
        request.user,
        initial={
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email or '',
            'nickname': prof.nickname or request.user.username,
            'bio': prof.bio,
            'profile_photo': prof.profile_photo,
            'native_lang': prof.native_lang or '',
            'learning_langs': learning_lang_initial_from_stored(prof.learning_langs),
            'language_level': prof.language_level or '',
            'user_birthday': prof.user_birthday,
            'nationality': prof.nationality,
        },
    )
    return render(request, 'accounts/edit_profile.html', {
        'form': form,
        'profile': prof,
    })


@login_required
def onboarding(request):
    """First-time (or incomplete) profile completion; required before main app routes."""
    prof = _get_profile(request.user)
    if prof.is_complete():
        return redirect('w2w_main')
    if request.method == 'POST':
        form = OnboardingProfileForm(request.user, request.POST)
        if form.is_valid():
            _apply_profile_from_onboarding_form(request.user, prof, form.cleaned_data)
            prof.mark_onboarding_complete()
            messages.success(
                request,
                'You are set up. You will use this to understand the W2W website.',
            )
            return redirect('w2w_tutorial')
        return render(request, 'accounts/onboarding.html', {
            'form': form,
            'profile': prof,
        })

    form = OnboardingProfileForm(
        request.user,
        initial={
            'email': request.user.email or '',
            'nickname': prof.nickname or request.user.username,
            'native_lang': prof.native_lang or '',
            'learning_langs': learning_lang_initial_from_stored(prof.learning_langs),
            'language_level': prof.language_level or '',
        },
    )
    return render(request, 'accounts/onboarding.html', {
        'form': form,
        'profile': prof,
    })


@login_required
def followers_list(request):
    """List of users who follow the current user (my followers)."""
    followers = User.objects.filter(following_set__following=request.user).distinct()
    return render(request, 'accounts/follow_list.html', {
        'title': 'Followers',
        'users': followers,
    })


@login_required
def following_list(request):
    """List of users the current user has followed (people I follow)."""
    following = User.objects.filter(followers_set__follower=request.user).distinct()
    return render(request, 'accounts/follow_list.html', {
        'title': 'Following',
        'users': following,
    })


@login_required
def user_followers_list(request, user_id):
    """List of users who follow this user (public)."""
    target = get_object_or_404(User, pk=user_id)
    users = User.objects.filter(following_set__following=target).distinct()
    target_prof = _get_profile(target)
    return render(request, 'accounts/follow_list.html', {
        'title': f'Followers of {target_prof.display_name()}',
        'users': users,
        'back_user_id': user_id,
    })


@login_required
def user_following_list(request, user_id):
    """List of users this user follows (public)."""
    target = get_object_or_404(User, pk=user_id)
    users = User.objects.filter(followers_set__follower=target).distinct()
    target_prof = _get_profile(target)
    return render(request, 'accounts/follow_list.html', {
        'title': f'Following by {target_prof.display_name()}',
        'users': users,
        'back_user_id': user_id,
    })


@login_required
def user_profile(request, user_id):
    other = get_object_or_404(User, pk=user_id)
    if other == request.user:
        return redirect('profile')
    prof = _get_profile(other)
    follower_count = Follow.objects.filter(following=other).count()
    following_count = Follow.objects.filter(follower=other).count()
    is_following = Follow.objects.filter(follower=request.user, following=other).exists()
    user_posts = Post.objects.filter(author=other)[:20]
    return render(request, 'accounts/user_profile.html', {
        'other': other,
        'profile': prof,
        'follower_count': follower_count,
        'following_count': following_count,
        'is_following': is_following,
        'user_posts': user_posts,
    })


@login_required
@require_POST
def follow_user(request, user_id):
    other = get_object_or_404(User, pk=user_id)
    if other != request.user:
        Follow.objects.get_or_create(follower=request.user, following=other)
        # Notify the followed user if they want follow notifications
        settings_obj, _ = NotificationSetting.objects.get_or_create(user=other)
        if settings_obj.notify_follow:
            from django.urls import reverse
            Notification.objects.create(
                user=other,
                kind='follow',
                text=f'{_get_profile(request.user).display_name()} started following you.',
                link=reverse('user_profile', args=[request.user.id]),
            )
    return redirect('user_profile', user_id=user_id)


@login_required
@require_POST
def unfollow_user(request, user_id):
    Follow.objects.filter(follower=request.user, following_id=user_id).delete()
    return redirect('user_profile', user_id=user_id)


@login_required
def notifications_view(request):
    notifs = request.user.notifications.all()[:50]
    return render(request, 'accounts/notifications.html', {'notifications': notifs})


@login_required
def mark_notification_read(request, pk):
    n = get_object_or_404(Notification, pk=pk, user=request.user)
    n.read = True
    n.save()
    if n.link:
        return redirect(n.link)
    return redirect('notifications')


@login_required
def settings_view(request):
    settings_obj, _ = NotificationSetting.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        if request.POST.get('action') == 'delete_account':
            request.user.delete()
            logout(request)
            return redirect('landing')
        settings_obj.notify_follow = request.POST.get('notify_follow') == 'on'
        settings_obj.notify_like = request.POST.get('notify_like') == 'on'
        settings_obj.notify_comment = request.POST.get('notify_comment') == 'on'
        settings_obj.notify_message = request.POST.get('notify_message') == 'on'
        settings_obj.save()
        return redirect('settings')
    return render(request, 'accounts/settings.html', {'notification_settings': settings_obj})
