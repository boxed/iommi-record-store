"""
Settings for the iommi record store example app.

The project serves two sites from one codebase, switched per-request by hostname
(see record_store.middleware.domain_url_conf_switch):

  - External storefront  (store.localhost)  -> record_store.urls_external
  - Internal back-office  (internal.localhost) -> record_store.urls_internal

ROOT_URLCONF points at a blank urlconf; the middleware overrides request.urlconf
before Django resolves the URL.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = 'dev-only-not-secret-change-in-production'  # noqa: S105 - example app
DEBUG = True

# Both hostnames resolve to 127.0.0.1 via /etc/hosts (or just use *.localhost which
# modern browsers resolve to loopback automatically).
ALLOWED_HOSTS = [
    'store.localhost',
    'internal.localhost',
    'localhost',
    '127.0.0.1',
]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'iommi',
    'core.apps.CoreConfig',
    'catalog',
    'sales',
    'purchasing',
    'rentals',
    'store',
    'internal',
]

MIDDLEWARE = [
    # Must run first: chooses the urlconf based on the hostname.
    'record_store.middleware.domain_url_conf_switch',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    # Must run before CsrfViewMiddleware so its process_view intercepts the
    # live edit POST before CSRF validation rejects it (the underlying view
    # is not csrf_exempt).
    'iommi.live_edit.Middleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # Gate the internal site behind staff login.
    'record_store.middleware.internal_login_required',
    'iommi.sql_trace.Middleware',
    'iommi.main_menu.main_menu_middleware',
    'iommi.middleware',
]

ROOT_URLCONF = 'record_store.urls_blank'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'record_store.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

AUTH_USER_MODEL = 'core.User'
AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Europe/Stockholm'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Magic-link emails just print to the console in this example app.
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = 'noreply@records.example'

# iommi (style registered in core.apps.CoreConfig.ready)
IOMMI_DEFAULT_STYLE = 'record_store'
IOMMI_MAIN_MENU = 'record_store.menu.menu'

# Where the internal login form lives (used by internal_login_required).
LOGIN_URL = '/login/'

# Hostnames for each site. Used by the middleware and to build cross-site links.
EXTERNAL_HOST = 'store.localhost'
INTERNAL_HOST = 'internal.localhost'


try:
    from .settings_local import *
except ImportError:
    pass
