"""python-social-auth pipeline steps for W2W accounts."""


def ensure_profile_and_notifications(backend, user, response, *args, **kwargs):
    """Mirror register_view: Profile + NotificationSetting for new OAuth users."""
    from .models import Profile, NotificationSetting

    nickname = (user.first_name or '').strip()
    if not nickname and user.email and '@' in user.email:
        nickname = user.email.split('@', 1)[0]
    if not nickname:
        nickname = user.username

    Profile.objects.get_or_create(user=user, defaults={'nickname': nickname})
    NotificationSetting.objects.get_or_create(user=user)
    return {}
