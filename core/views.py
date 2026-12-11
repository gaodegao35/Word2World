import json
import uuid
import random
from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.conf import settings
from django.db import transaction
from accounts.models import Profile, Follow, W2WMatchRequest, LANG_CHOICES
from .services import transcript_audio, chat_with_gemini
from . import daily_client

W2W_TOPICS = {
    'food': "What's your favorite food, and why do you love it?",
    'sports': 'Which sport do you enjoy the most, playing or watching?',
    'music': "What's your favorite type of music, and which artist do you recommend?",
    'travelling': 'If you could travel anywhere this year, where would you go first?',
    'habits': 'What daily habit has improved your life the most recently?',
    'movies': 'What movie do you never get tired of watching, and why?',
}


def _pick_topic_key():
    return random.choice(list(W2W_TOPICS.keys()))


def _parse_learning_langs(raw):
    if not raw:
        return []
    aliases = {}
    for code, label in LANG_CHOICES:
        c = (code or '').strip().lower()
        l = (label or '').strip().lower()
        if c:
            aliases[c] = c
        if l:
            aliases[l] = c
    # Common aliases users type in free text.
    aliases.update({
        'english': 'en',
        'chinese': 'zh',
        'mandarin': 'zh',
        'spanish': 'es',
        'japanese': 'ja',
        'french': 'fr',
        'korean': 'ko',
        'german': 'de',
        'thai': 'th',
        '中文': 'zh',
        '英语': 'en',
        '英文': 'en',
        '西班牙语': 'es',
        '日语': 'ja',
        '法语': 'fr',
        '韩语': 'ko',
        '德语': 'de',
        '泰语': 'th',
    })
    out = []
    for item in raw.split(','):
        token = (item or '').strip().lower()
        if not token:
            continue
        normalized = aliases.get(token, token)
        out.append(normalized)
    return out


def _is_compatible(my_req, candidate):
    if my_req.preference == W2WMatchRequest.PREF_NONE:
        return candidate.preference == W2WMatchRequest.PREF_NONE
    if my_req.preference == W2WMatchRequest.PREF_TEACH:
        cand_learning = _parse_learning_langs(candidate.learning_langs)
        return (
            candidate.preference == W2WMatchRequest.PREF_LEARN
            and bool(my_req.native_lang)
            and my_req.native_lang in cand_learning
        )
    if my_req.preference == W2WMatchRequest.PREF_LEARN:
        my_learning = _parse_learning_langs(my_req.learning_langs)
        return (
            candidate.preference == W2WMatchRequest.PREF_TEACH
            and bool(candidate.native_lang)
            and candidate.native_lang in my_learning
        )
    return False


def landing(request):
    if request.user.is_authenticated:
        return redirect('w2w_main')
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            return redirect('w2w_main')
    else:
        form = AuthenticationForm()
    return render(request, 'core/landing.html', {'login_form': form})


@login_required
def w2w_main(request):
    """Main W2W page: profile + W2W, then matching, then Daily room or Gemini voice fallback."""
    daily_on = bool((getattr(settings, 'DAILY_API_KEY', None) or '').strip())
    join_room = (request.GET.get('join') or '').strip()
    join_topic = (request.GET.get('topic') or '').strip().lower()
    if join_topic not in W2W_TOPICS:
        join_topic = ''
    return render(request, 'core/w2w_main.html', {
        'daily_enabled': daily_on,
        'daily_join_room': join_room,
        'daily_join_topic': join_topic,
        'daily_join_topic_prompt': W2W_TOPICS.get(join_topic, ''),
    })


@login_required
@require_POST
def w2w_start_match(request):
    """Clear W2W chat history so the next conversation is fresh. Called when user clicks Start matching."""
    if 'w2w_chat_history' in request.session:
        del request.session['w2w_chat_history']
    W2WMatchRequest.objects.filter(user=request.user).delete()
    return JsonResponse({'ok': True})


@login_required
@require_POST
def w2w_random_match(request):
    """
    Random matching queue endpoint.
    Actions:
      - start: create waiting request
      - poll: check + try matching
      - cancel: remove current user's active requests
    """
    try:
        body = json.loads(request.body) if request.body else {}
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    action = (body.get('action') or 'poll').strip().lower()
    if action == 'cancel':
        W2WMatchRequest.objects.filter(user=request.user).delete()
        return JsonResponse({'ok': True, 'state': 'cancelled'})

    prof, _ = Profile.objects.get_or_create(
        user=request.user,
        defaults={'nickname': request.user.username},
    )

    if action == 'start':
        pref = (body.get('preference') or W2WMatchRequest.PREF_NONE).strip().lower()
        allowed = {x[0] for x in W2WMatchRequest.PREF_CHOICES}
        if pref not in allowed:
            pref = W2WMatchRequest.PREF_NONE
        W2WMatchRequest.objects.filter(user=request.user).delete()
        req = W2WMatchRequest.objects.create(
            user=request.user,
            preference=pref,
            native_lang=(prof.native_lang or '').strip().lower(),
            learning_langs=(prof.learning_langs or '').strip().lower(),
            status=W2WMatchRequest.STATUS_WAITING,
        )
        return JsonResponse({'ok': True, 'state': 'waiting', 'request_id': req.id})

    req_id = body.get('request_id')
    if not req_id:
        return JsonResponse({'error': 'Missing request_id'}, status=400)
    try:
        req_id = int(req_id)
    except (TypeError, ValueError):
        return JsonResponse({'error': 'Invalid request_id'}, status=400)

    try:
        my_req = W2WMatchRequest.objects.get(id=req_id, user=request.user)
    except W2WMatchRequest.DoesNotExist:
        return JsonResponse({'ok': False, 'state': 'cancelled'})

    if my_req.status == W2WMatchRequest.STATUS_MATCHED:
        return JsonResponse({
            'ok': True,
            'state': 'matched',
            'room_name': my_req.room_name,
            'room_url': my_req.room_url,
            'topic_key': my_req.topic_key,
            'topic_prompt': W2W_TOPICS.get(my_req.topic_key, ''),
        })

    daily_on = bool((getattr(settings, 'DAILY_API_KEY', None) or '').strip())
    with transaction.atomic():
        try:
            my_req = W2WMatchRequest.objects.select_for_update().get(
                id=req_id,
                user=request.user,
                status=W2WMatchRequest.STATUS_WAITING,
            )
        except W2WMatchRequest.DoesNotExist:
            return JsonResponse({'ok': False, 'state': 'cancelled'})

        candidates = list(
            W2WMatchRequest.objects.select_for_update()
            .filter(status=W2WMatchRequest.STATUS_WAITING)
            .exclude(user=request.user)
            .order_by('created_at')
        )
        partner_req = None
        for candidate in candidates:
            if _is_compatible(my_req, candidate):
                partner_req = candidate
                break

        if not partner_req:
            return JsonResponse({'ok': True, 'state': 'waiting'})

        room_name = f'w2w-{uuid.uuid4().hex[:12]}'
        room_url = ''
        if daily_on:
            room_data, room_err = daily_client.create_room(room_name)
            if room_err:
                return JsonResponse({'error': room_err}, status=502)
            room_name = room_data.get('name', room_name)
            room_url = room_data.get('url', '')

        topic_key = _pick_topic_key()
        my_req.status = W2WMatchRequest.STATUS_MATCHED
        my_req.partner = partner_req.user
        my_req.room_name = room_name
        my_req.room_url = room_url
        my_req.topic_key = topic_key
        my_req.save(update_fields=['status', 'partner', 'room_name', 'room_url', 'topic_key', 'updated_at'])

        partner_req.status = W2WMatchRequest.STATUS_MATCHED
        partner_req.partner = my_req.user
        partner_req.room_name = room_name
        partner_req.room_url = room_url
        partner_req.topic_key = topic_key
        partner_req.save(update_fields=['status', 'partner', 'room_name', 'room_url', 'topic_key', 'updated_at'])

    return JsonResponse({
        'ok': True,
        'state': 'matched',
        'room_name': room_name,
        'room_url': room_url,
        'topic_key': topic_key,
        'topic_prompt': W2W_TOPICS.get(topic_key, ''),
    })


@login_required
@require_POST
def w2w_chat(request):
    """POST JSON { message }. Chat with Gemini; return { response }. Session holds history."""
    import json
    try:
        body = json.loads(request.body) if request.body else {}
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    message = (body.get('message') or '').strip()
    if not message:
        return JsonResponse({'error': 'Missing message'}, status=400)
    history = request.session.get('w2w_chat_history', [])
    response_text, new_history = chat_with_gemini(history, message)
    request.session['w2w_chat_history'] = new_history
    if response_text is None:
        return JsonResponse({'error': 'Chat failed. Check GEMINI_API_KEY in .env.'}, status=502)
    return JsonResponse({'response': response_text})


@login_required
def w2w_tutorial(request):
    """Sidebar W2W = tutorial with link to start real W2W."""
    return render(request, 'core/w2w_tutorial.html')


@login_required
@require_POST
def w2w_daily_session(request):
    """
    Create a Daily room + token (host) or mint token for an existing room (guest).
    See https://docs.daily.co/reference/rest-api/rooms/create-room
    and https://docs.daily.co/reference/rest-api/meeting-tokens/create-meeting-token
    """
    try:
        body = json.loads(request.body) if request.body else {}
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    prof, _ = Profile.objects.get_or_create(
        user=request.user,
        defaults={'nickname': request.user.username},
    )
    user_name = prof.display_name()

    action = (body.get('action') or 'create').strip().lower()

    if action == 'create':
        room_name = f'w2w-{uuid.uuid4().hex[:12]}'
        data, err = daily_client.create_room(room_name)
        if err:
            return JsonResponse({'error': err}, status=502)
        room_url = data.get('url')
        name = data.get('name', room_name)
        tok, err = daily_client.create_meeting_token(
            name, user_name, is_owner=True, django_user_id=request.user.id
        )
        if err:
            return JsonResponse({'error': err}, status=502)
        return JsonResponse({
            'room_name': name,
            'room_url': room_url,
            'token': tok.get('token'),
        })

    if action == 'join':
        room_name = (body.get('room_name') or '').strip()
        if not room_name:
            return JsonResponse({'error': 'Missing room_name'}, status=400)
        check, err = daily_client.get_room(room_name)
        if err or not check:
            return JsonResponse({'error': err or 'Room not found'}, status=404)
        tok, err = daily_client.create_meeting_token(
            room_name, user_name, is_owner=False, django_user_id=request.user.id
        )
        if err:
            return JsonResponse({'error': err}, status=502)
        return JsonResponse({
            'room_name': room_name,
            'room_url': check.get('url'),
            'token': tok.get('token'),
        })

    return JsonResponse({'error': 'Invalid action (use create or join)'}, status=400)


@login_required
def w2w_partner_summary(request, user_id):
    """JSON for post-call modal: public profile snippet + follow state."""
    if int(user_id) == request.user.id:
        return JsonResponse({'error': 'invalid'}, status=400)
    try:
        u = User.objects.select_related('profile').get(pk=user_id)
    except User.DoesNotExist:
        return JsonResponse({'error': 'not found'}, status=404)
    prof, _ = Profile.objects.get_or_create(user=u, defaults={'nickname': u.username})
    is_following = Follow.objects.filter(follower=request.user, following=u).exists()
    avatar = prof.avatar_url() or (prof.profile_photo or '')
    return JsonResponse({
        'id': u.id,
        'username': u.username,
        'display_name': prof.display_name(),
        'avatar_url': avatar,
        'bio': (prof.bio or '')[:280],
        'language_level': prof.get_language_level_display(),
        'is_following': is_following,
        'profile_url': request.build_absolute_uri(reverse('user_profile', args=[u.id])),
    })


@login_required
@require_POST
def transcript(request):
    """POST multipart with 'audio' file. Returns JSON {text} (transcript) or {error}. Uses Gemini for speech-to-text."""
    audio = request.FILES.get('audio')
    if not audio:
        return JsonResponse({'error': 'No audio file'}, status=400)
    api_key = (getattr(settings, 'GEMINI_API_KEY', None) or '').strip()
    if not api_key:
        return JsonResponse({'error': 'Add GEMINI_API_KEY to .env for voice.'}, status=502)
    me, _ = Profile.objects.get_or_create(
        user=request.user,
        defaults={'nickname': request.user.username},
    )
    allowed_codes = set()
    if me.native_lang:
        allowed_codes.add((me.native_lang or '').strip().lower())
    allowed_codes.update(_parse_learning_langs(me.learning_langs))

    partner_id = (request.POST.get('partner_user_id') or '').strip()
    if partner_id.isdigit():
        try:
            partner_user = User.objects.get(pk=int(partner_id))
            partner_prof, _ = Profile.objects.get_or_create(
                user=partner_user,
                defaults={'nickname': partner_user.username},
            )
            if partner_prof.native_lang:
                allowed_codes.add((partner_prof.native_lang or '').strip().lower())
            allowed_codes.update(_parse_learning_langs(partner_prof.learning_langs))
        except User.DoesNotExist:
            pass

    code_to_label = {str(c).strip().lower(): str(n) for c, n in LANG_CHOICES}
    known_codes = {str(c).strip().lower() for c, _ in LANG_CHOICES}
    allowed_codes = {c for c in allowed_codes if c in known_codes}

    allowed_languages = []
    for code in allowed_codes:
        if not code:
            continue
        allowed_languages.append(code_to_label.get(code, code))

    text = transcript_audio(
        audio,
        allowed_languages=allowed_languages,
        allowed_language_codes=sorted(list(allowed_codes)),
    )
    if text is None:
        return JsonResponse({'error': 'Transcription failed. Check GEMINI_API_KEY and try again.'}, status=502)
    return JsonResponse({'text': text})
