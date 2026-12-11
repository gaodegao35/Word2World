from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

# Seven app-wide language codes (native + practice pickers, DB-validated)
LANG_CHOICES = [
    ('en', 'English'),
    ('zh', 'Chinese'),
    ('es', 'Spanish'),
    ('ja', 'Japanese'),
    ('fr', 'French'),
    ('ko', 'Korean'),
    ('th', 'Thai'),
]

# Native language: unset + same seven codes (model + forms)
NATIVE_LANG_CHOICES = [('', '— Select —')] + list(LANG_CHOICES)

# Practice language: optional empty + same seven codes as LANG_CHOICES
LEARNING_LANG_CHOICES = [('', '— Optional —')] + list(LANG_CHOICES)

LANGUAGE_LEVEL_CHOICES = [
    ('', '— Select —'),
    ('beginner', 'Beginner'),
    ('elementary', 'Elementary'),
    ('intermediate', 'Intermediate'),
    ('advanced', 'Advanced'),
    ('proficient', 'Proficient'),
]

# Valid non-empty codes for is_complete() (exclude unset '')
_VALID_NATIVE_LANG_CODES = frozenset(code for code, _ in LANG_CHOICES)
_VALID_LANGUAGE_LEVEL_CODES = frozenset(code for code, _ in LANGUAGE_LEVEL_CHOICES if code)


class Attachment(models.Model):
    """Profile avatar attachment."""
    TYPE_IMAGE = 'image'
    TYPE_CHOICES = [
        (TYPE_IMAGE, 'Image'),
    ]

    name = models.CharField(max_length=255, blank=True)
    file = models.ImageField(upload_to='attachments/%Y/%m/', blank=True, null=True)
    attachment_type = models.CharField(max_length=20, choices=TYPE_CHOICES, blank=True, default=TYPE_IMAGE)
    used_in = models.CharField(max_length=50, blank=True, default='profile')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name or str(self.pk)


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    nickname = models.CharField(max_length=100, blank=True)
    bio = models.TextField(blank=True)
    profile_photo = models.URLField(blank=True, max_length=500)  # optional external URL fallback
    avatar = models.OneToOneField(
        Attachment, on_delete=models.SET_NULL, null=True, blank=True, related_name='profile_owner'
    )  # ERD: FK attachment_id for profile picture
    native_lang = models.CharField(max_length=10, choices=NATIVE_LANG_CHOICES, default='', blank=True)
    learning_langs = models.CharField(
        max_length=10,
        blank=True,
        default='',
        choices=LEARNING_LANG_CHOICES,
        help_text='One language you want to practice (same seven options as native language).',
    )
    language_level = models.CharField(
        max_length=20,
        choices=LANGUAGE_LEVEL_CHOICES,
        default='',
        blank=True,
        help_text='Overall level in languages you are learning / practicing',
    )
    user_birthday = models.DateField(null=True, blank=True)
    nationality = models.CharField(max_length=100, blank=True)
    # Audit: first time required profile fields were satisfied (see mark_onboarding_complete).
    onboarding_completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.nickname or self.user.username

    def display_name(self):
        return self.nickname or self.user.username

    def learning_langs_list(self):
        if not self.learning_langs:
            return []
        return [c.strip() for c in self.learning_langs.split(',') if c.strip()]

    def avatar_url(self):
        """Profile picture: uploaded avatar or profile_photo URL."""
        if self.avatar and self.avatar.file:
            return self.avatar.file.url
        return self.profile_photo or None

    def is_complete(self):
        """
        True when required profile fields are set: user email, nickname, native language, and level.
        Gating does not use onboarding_completed_at; that field is audit-only (see mark_onboarding_complete).
        """
        user = self.user
        email = (user.email or '').strip()
        if not email:
            return False
        nickname = (self.nickname or '').strip()
        if not nickname:
            return False
        native = (self.native_lang or '').strip()
        if native not in _VALID_NATIVE_LANG_CODES:
            return False
        level = (self.language_level or '').strip()
        if level not in _VALID_LANGUAGE_LEVEL_CODES:
            return False
        return True

    def mark_onboarding_complete(self, commit=True):
        """Set onboarding_completed_at once when is_complete() first becomes true (audit trail)."""
        if not self.is_complete():
            return
        if self.onboarding_completed_at is not None:
            return
        self.onboarding_completed_at = timezone.now()
        if commit:
            self.save(update_fields=['onboarding_completed_at'])


class Follow(models.Model):
    follower = models.ForeignKey(User, on_delete=models.CASCADE, related_name='following_set')
    following = models.ForeignKey(User, on_delete=models.CASCADE, related_name='followers_set')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['follower', 'following']


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    kind = models.CharField(max_length=50)  # e.g. 'follow', 'like', 'comment', 'message'
    text = models.CharField(max_length=500)
    link = models.CharField(max_length=500, blank=True)
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class NotificationSetting(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='notification_settings')
    notify_follow = models.BooleanField(default=True)
    notify_like = models.BooleanField(default=True)
    notify_comment = models.BooleanField(default=True)
    notify_message = models.BooleanField(default=True)


class W2WMatchRequest(models.Model):
    PREF_TEACH = 'teach'
    PREF_LEARN = 'learn'
    PREF_NONE = 'no_preference'
    PREF_CHOICES = [
        (PREF_TEACH, 'I want to teach'),
        (PREF_LEARN, 'I want to learn'),
        (PREF_NONE, 'No preference'),
    ]

    STATUS_WAITING = 'waiting'
    STATUS_MATCHED = 'matched'
    STATUS_CHOICES = [
        (STATUS_WAITING, 'Waiting'),
        (STATUS_MATCHED, 'Matched'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='w2w_match_requests')
    partner = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='w2w_partner_requests'
    )
    preference = models.CharField(max_length=20, choices=PREF_CHOICES, default=PREF_NONE)
    native_lang = models.CharField(max_length=10, blank=True, default='')
    learning_langs = models.CharField(max_length=100, blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_WAITING)
    room_name = models.CharField(max_length=100, blank=True, default='')
    room_url = models.URLField(blank=True, default='')
    topic_key = models.CharField(max_length=32, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['user', 'status']),
        ]
