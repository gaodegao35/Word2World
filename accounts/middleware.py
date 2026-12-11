"""
Redirect authenticated users with incomplete profiles to onboarding before using the main app.
"""

from django.shortcuts import redirect


class OnboardingRequiredMiddleware:
    """
    After login, users must finish onboarding (see Profile.is_complete).
    Paths in _EXEMPT_PREFIXES are always allowed for authenticated users.
    """

    _EXEMPT_PREFIXES = (
        "/admin/",
        "/static/",
        "/media/",
        "/oauth/",
        "/onboarding/",
        "/post-login/",
        "/logout/",
        "/login/",
        "/register/",
        # Allow profile + account settings while onboarding incomplete (edit_profile marks complete).
        "/profile/",
        "/settings/",
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            path = request.path or "/"
            exempt = any(path.startswith(p) for p in self._EXEMPT_PREFIXES)
            if not exempt:
                from .models import Profile

                profile, _ = Profile.objects.get_or_create(user=request.user)
                if not profile.is_complete():
                    return redirect("onboarding")
        return self.get_response(request)
