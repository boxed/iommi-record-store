"""
Per-request site selection.

Two sites live in one codebase, distinguished by hostname:

  store.localhost     -> external storefront  (record_store.urls_external)
  internal.localhost  -> internal back-office (record_store.urls_internal)

``domain_url_conf_switch`` runs first in the middleware stack and rewrites
``request.urlconf`` before Django resolves the URL. ``internal_login_required``
then gates the whole internal site behind a logged-in staff user.
"""

from django.conf import settings
from django.http import HttpResponseRedirect


def host_of(request):
    host, _, _ = request.get_host().partition(':')
    return host


def is_internal_request(request):
    return getattr(request, 'is_internal_host', False)


def domain_url_conf_switch(get_response):
    def middleware(request):
        host = host_of(request)
        if host == settings.INTERNAL_HOST:
            request.is_internal_host = True
            request.urlconf = 'record_store.urls_internal'
        else:
            # Everything else (store.localhost, localhost, 127.0.0.1) is the storefront.
            request.is_internal_host = False
            request.urlconf = 'record_store.urls_external'
        return get_response(request)

    return middleware


# Paths on the internal site reachable without being logged in.
INTERNAL_ANONYMOUS_ALLOW_LIST = [
    '/login/',
    '/logout/',
    '/static/',
    '/admin/',
]


def internal_login_required(get_response):
    def middleware(request):
        if is_internal_request(request):
            allowed = any(request.path.startswith(p) for p in INTERNAL_ANONYMOUS_ALLOW_LIST)
            if not allowed and not (request.user.is_authenticated and request.user.is_staff):
                return HttpResponseRedirect(f'{settings.LOGIN_URL}?next={request.path}')
        return get_response(request)

    return middleware
