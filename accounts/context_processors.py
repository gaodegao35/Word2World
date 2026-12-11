def header_context(request):
    if request.user.is_authenticated:
        from .models import Profile
        Profile.objects.get_or_create(user=request.user)
        unread = request.user.notifications.filter(read=False).count()
        return {'unread_notifications': unread, 'user_profile': request.user.profile}
    return {'unread_notifications': 0, 'user_profile': None}
