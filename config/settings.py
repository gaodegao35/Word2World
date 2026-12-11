"""
Django settings for W2W (Django frontend) project.
"""
import os
from configparser import ConfigParser
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
# Load .env from project root
load_dotenv(BASE_DIR / '.env')

CONFIG = ConfigParser()
CONFIG.read(BASE_DIR / 'config.ini')

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'dev-secret-change-in-production')

# API keys (from .env)
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY', '')  # for W2W real-time transcript (Whisper)
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')   # for translation in Community and Chat
# Daily.co — W2W video/voice rooms + live transcription (https://docs.daily.co/reference)
DAILY_API_KEY = os.environ.get('DAILY_API_KEY', '')

# Google OAuth: only config.ini [GoogleOAuth2] — do not duplicate in .env
if CONFIG.has_section('GoogleOAuth2'):
    SOCIAL_AUTH_GOOGLE_OAUTH2_KEY = CONFIG.get(
        'GoogleOAuth2', 'client_id', fallback=''
    ).strip()
    SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET = CONFIG.get(
        'GoogleOAuth2', 'client_secret', fallback=''
    ).strip()
else:
    SOCIAL_AUTH_GOOGLE_OAUTH2_KEY = ''
    SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET = ''
SOCIAL_AUTH_GOOGLE_OAUTH2_AUTH_EXTRA_ARGUMENTS = {'prompt': 'select_account'}
SOCIAL_AUTH_GOOGLE_OAUTH2_EXTRA_DATA = ['fullname', 'picture']

DEBUG = True

ALLOWED_HOSTS = ['localhost', '127.0.0.1', '34.202.144.33', 'team18.cmu-webapps.com']
# django.test.Client and automated smoke scripts use Host: testserver by default
if DEBUG:
    ALLOWED_HOSTS = list(dict.fromkeys(ALLOWED_HOSTS + ['testserver']))

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'social_django',
    'core',
    'accounts',
    'community',
    'chat',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'social_django.middleware.SocialAuthExceptionMiddleware',
    'accounts.middleware.OnboardingRequiredMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'social_django.context_processors.backends',
                'social_django.context_processors.login_redirect',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'accounts.context_processors.header_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

if os.environ.get('USE_SQLITE', '').strip().lower() in {'1', 'true', 'yes'}:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ.get('DB_NAME', 'w2w_db'),
            'USER': os.environ.get('DB_USER', ''),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', '5432'),
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Post media upload limits
POST_IMAGE_MAX_SIZE = 10 * 1024 * 1024
POST_VIDEO_MAX_SIZE = 50 * 1024 * 1024
POST_AUDIO_MAX_SIZE = 20 * 1024 * 1024

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = '/'  # landing (email login on same page)
LOGIN_REDIRECT_URL = '/post-login/'  # then router sends to onboarding or W2W
LOGOUT_REDIRECT_URL = '/'

AUTHENTICATION_BACKENDS = (
    'social_core.backends.google.GoogleOAuth2',
    'django.contrib.auth.backends.ModelBackend',
)

SOCIAL_AUTH_LOGIN_REDIRECT_URL = '/post-login/'
SOCIAL_AUTH_NEW_USER_REDIRECT_URL = '/post-login/'
# Where to send users when OAuth raises SocialAuthBaseException (used by SocialAuthExceptionMiddleware)
SOCIAL_AUTH_LOGIN_ERROR_URL = '/'

SOCIAL_AUTH_PIPELINE = (
    'social_core.pipeline.social_auth.social_details',
    'social_core.pipeline.social_auth.social_uid',
    'social_core.pipeline.social_auth.auth_allowed',
    'social_core.pipeline.social_auth.social_user',
    'social_core.pipeline.user.get_username',
    'social_core.pipeline.user.create_user',
    'social_core.pipeline.social_auth.associate_user',
    'social_core.pipeline.social_auth.load_extra_data',
    'social_core.pipeline.user.user_details',
    'accounts.pipeline.ensure_profile_and_notifications',
)
