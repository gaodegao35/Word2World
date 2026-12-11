from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import LANG_CHOICES, LANGUAGE_LEVEL_CHOICES, LEARNING_LANG_CHOICES, NATIVE_LANG_CHOICES


def learning_lang_initial_from_stored(stored):
    """Pick one code from stored value for single-select (legacy data may be comma-separated)."""
    if not (stored or '').strip():
        return ''
    allowed = {code for code, _ in LANG_CHOICES}
    for p in stored.split(','):
        p = p.strip().lower()
        if p in allowed:
            return p
    return ''


class EditProfileForm(forms.Form):
    """
    Full profile edit (settings). Shared field definitions and validators;
    OnboardingProfileForm subclasses this with a reduced field set.
    """

    first_name = forms.CharField(
        required=False,
        max_length=150,
        label='First name',
        widget=forms.TextInput(attrs={'autocomplete': 'given-name', 'placeholder': 'Optional'}),
    )
    last_name = forms.CharField(
        required=False,
        max_length=150,
        label='Last name',
        widget=forms.TextInput(attrs={'autocomplete': 'family-name', 'placeholder': 'Optional'}),
    )
    email = forms.EmailField(
        required=True,
        label='Email',
        widget=forms.EmailInput(attrs={'autocomplete': 'email'}),
    )
    nickname = forms.CharField(
        required=True,
        max_length=100,
        label='Display name',
        help_text='How you appear to partners and in the community.',
        widget=forms.TextInput(attrs={'autocomplete': 'nickname', 'placeholder': 'e.g. Alex'}),
    )
    bio = forms.CharField(
        required=False,
        label='Bio',
        widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Optional — interests, level, what you want to practice'}),
    )
    profile_photo = forms.URLField(
        required=False,
        label='Profile image URL',
        help_text='Optional. Used only if you do not upload a photo below.',
        widget=forms.URLInput(attrs={'placeholder': 'https://…'}),
    )
    native_lang = forms.ChoiceField(
        choices=NATIVE_LANG_CHOICES,
        required=True,
        label='Native language',
        help_text='Language you speak best.',
    )
    learning_langs = forms.ChoiceField(
        choices=LEARNING_LANG_CHOICES,
        required=False,
        label='Language you want to practice',
        help_text='Same list as native language — pick one you are focusing on now.',
    )
    language_level = forms.ChoiceField(
        choices=LANGUAGE_LEVEL_CHOICES,
        required=True,
        label='Language level',
        help_text='Your level in the languages you are learning or practicing.',
    )
    user_birthday = forms.DateField(
        required=False,
        label='Birthday',
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    nationality = forms.CharField(
        required=False,
        max_length=100,
        label='Nationality or region',
        widget=forms.TextInput(attrs={'placeholder': 'Optional'}),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip()
        if not email:
            raise forms.ValidationError('Email is required.')
        exists = (
            User.objects.filter(email__iexact=email)
            .exclude(pk=self.user.pk)
            .exists()
        )
        if exists:
            raise forms.ValidationError('This email is already in use by another account.')
        return email

    def clean_nickname(self):
        nick = (self.cleaned_data.get('nickname') or '').strip()
        if not nick:
            raise forms.ValidationError('Display name is required.')
        return nick

    def clean_learning_langs(self):
        """Single code on Profile.learning_langs (CharField; list UI matches native language)."""
        code = (self.cleaned_data.get('learning_langs') or '').strip()
        return code


class OnboardingProfileForm(EditProfileForm):
    """First-time setup: only fields needed to activate a usable community profile."""

    ONBOARDING_DROP = (
        'first_name',
        'last_name',
        'bio',
        'profile_photo',
        'user_birthday',
        'nationality',
    )

    def __init__(self, user, *args, **kwargs):
        super().__init__(user, *args, **kwargs)
        for name in self.ONBOARDING_DROP:
            self.fields.pop(name, None)


class RegisterForm(UserCreationForm):
    """Registration with username, email, and password (ERD: users)."""
    email = forms.EmailField(required=True, max_length=254)

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].widget.attrs.update({'placeholder': 'your@email.com', 'autocomplete': 'email'})
        self.fields['username'].widget.attrs.update({'placeholder': 'Username', 'autocomplete': 'username'})
        for name in ('password1', 'password2'):
            self.fields[name].widget.attrs.update({'autocomplete': 'new-password'})

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email and User.objects.filter(email=email).exists():
            raise forms.ValidationError('A user with this email already exists.')
        return email
