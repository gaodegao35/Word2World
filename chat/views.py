from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q
from django.http import JsonResponse
from .models import DirectMessage


def _conversation_partners(request):
    """Users who have sent or received a DM with current user."""
    sent_to = User.objects.filter(received_dms__sender=request.user).distinct()
    received_from = User.objects.filter(sent_dms__receiver=request.user).distinct()
    return (sent_to | received_from).distinct().order_by('username')


@login_required
def chat_main(request):
    q = request.GET.get('q', '').strip()
    # Left list: if searching, show all users matching q; else show conversation partners
    partners = _conversation_partners(request)
    if q:
        search_users = User.objects.exclude(pk=request.user.pk).filter(
            Q(username__icontains=q) | Q(profile__nickname__icontains=q)
        ).distinct().order_by('username')[:30]
        partners = search_users
    else:
        partners = partners[:30]
    # Optional: select conversation
    selected_id = request.GET.get('with')
    selected_user = None
    chat_messages = []
    if selected_id:
        selected_user = get_object_or_404(User, pk=selected_id)
        msgs = DirectMessage.objects.filter(
            (Q(sender=request.user) & Q(receiver=selected_user)) |
            (Q(sender=selected_user) & Q(receiver=request.user))
        ).select_related('sender', 'receiver').order_by('created_at')
        chat_messages = list(msgs)

    if request.method == 'POST' and selected_user:
        content = request.POST.get('content', '').strip()
        if content:
            DirectMessage.objects.create(sender=request.user, receiver=selected_user, content=content)
        return redirect(reverse('chat_main') + '?with=' + str(selected_user.id))

    # Languages for translation menu
    LANG_NAMES = {
        'en': 'English',
        'zh': 'Chinese',
        'es': 'Spanish',
        'ja': 'Japanese',
        'fr': 'French',
        'ko': 'Korean',
        'th': 'Thai',
    }
    codes = request.user.profile.learning_langs_list()
    user_learning_lang = LANG_NAMES.get(codes[0], codes[0] if codes else 'en') if codes else 'English'
    native_code = (getattr(request.user.profile, 'native_lang', '') or '').strip()
    user_native_lang = LANG_NAMES.get(native_code) or (native_code or '—')
    supported_codes = ['zh', 'ja', 'en', 'ko', 'fr', 'es', 'th']
    excluded_langs = {user_learning_lang, user_native_lang}
    supported_translate_langs = [
        LANG_NAMES[code] for code in supported_codes
        if code in LANG_NAMES and LANG_NAMES[code] not in excluded_langs
    ]

    # Candidates for "start chat" modal: partner users (username order), then fallback users.
    partner_ids = list(_conversation_partners(request).values_list('id', flat=True))
    default_users = User.objects.exclude(pk=request.user.pk).exclude(id__in=partner_ids).order_by('username')[:12]
    modal_candidates = list(User.objects.filter(id__in=partner_ids).order_by('username')[:8]) + list(default_users)

    return render(request, 'chat/chat_main.html', {
        'partners': partners,
        'selected_user': selected_user,
        'chat_messages': chat_messages,
        'query': q,
        'user_learning_lang': user_learning_lang,
        'user_native_lang': user_native_lang,
        'supported_translate_langs': supported_translate_langs,
        'modal_candidates': modal_candidates,
    })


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
def start_chat(request, user_id):
    """Redirect to chat with this user selected."""
    get_object_or_404(User, pk=user_id)
    return redirect(reverse('chat_main') + '?with=' + str(user_id))
