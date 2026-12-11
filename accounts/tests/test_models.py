from django.contrib.auth.models import User
from django.test import TestCase

from accounts.models import Profile


class ProfileIsCompleteTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('testuser', 'user@test.com', 'secret')
        self.profile, _ = Profile.objects.get_or_create(user=self.user)

    def test_complete_when_required_fields_set(self):
        self.profile.nickname = 'Alex'
        self.profile.native_lang = 'en'
        self.profile.language_level = 'beginner'
        self.profile.save()
        self.assertTrue(self.profile.is_complete())

    def test_incomplete_when_email_blank(self):
        self.user.email = ''
        self.user.save()
        self.profile.nickname = 'Alex'
        self.profile.native_lang = 'en'
        self.profile.language_level = 'beginner'
        self.profile.save()
        self.assertFalse(self.profile.is_complete())

    def test_incomplete_when_nickname_blank(self):
        self.profile.nickname = ''
        self.profile.native_lang = 'en'
        self.profile.language_level = 'beginner'
        self.profile.save()
        self.assertFalse(self.profile.is_complete())

    def test_incomplete_when_native_lang_unset(self):
        self.profile.nickname = 'Alex'
        self.profile.native_lang = ''
        self.profile.language_level = 'beginner'
        self.profile.save()
        self.assertFalse(self.profile.is_complete())

    def test_incomplete_when_language_level_unset(self):
        self.profile.nickname = 'Alex'
        self.profile.native_lang = 'en'
        self.profile.language_level = ''
        self.profile.save()
        self.assertFalse(self.profile.is_complete())

    def test_onboarding_timestamp_not_used_for_gating(self):
        """Completeness is field-based; timestamp alone does not make profile complete."""
        self.profile.onboarding_completed_at = self.profile.user.date_joined
        self.profile.nickname = ''
        self.profile.native_lang = ''
        self.profile.language_level = ''
        self.profile.save()
        self.assertFalse(self.profile.is_complete())
