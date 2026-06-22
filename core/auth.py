"""
Passwordless magic-link authentication, shared by both sites.

Flow:
  1. /login/        enter email  -> we generate a 6-digit code, "email" it
  2. /login/code/   enter code   -> log in, redirect to ?next=

Both steps are iommi Forms. ``email`` and ``next`` ride along as hidden fields so
the flow doesn't depend on query-string preservation across POSTs.

The console email backend prints the code to the server log. Because this is an
example app, in DEBUG we also surface the code in a flash message so you can log
in without digging through the console.
"""

import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.core.mail import send_mail
from django.http import HttpResponseRedirect
from django.shortcuts import redirect

from record_store.iommi import Action, Field, Form

User = get_user_model()


def _safe(next_url):
    next_url = next_url or '/'
    return next_url if next_url.startswith('/') else '/'


def send_login_code(user):
    code = f'{secrets.randbelow(1_000_000):06d}'
    user.set_login_code(code)
    send_mail(
        subject='Your login code',
        message=f'Your login code is {code}. It expires in 15 minutes.',
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )
    return code


def _request_code_handler(form, **_):
    if not form.is_valid():
        return None
    request = form.get_request()
    email = (form.fields.email.value or '').strip().lower()
    next_url = _safe(form.fields.next.value)

    user = User.objects.filter(email__iexact=email).first()
    if user is None:
        messages.error(request, 'No account found for that email. Please register first.')
        return None

    code = send_login_code(user)
    messages.info(request, 'We emailed you a login code (check the server console).')
    if settings.DEBUG:
        messages.info(request, f'DEBUG: your login code is {code}')
    return HttpResponseRedirect(f'/login/code/?email={user.email}&next={next_url}')


class LoginRequestForm(Form):
    email = Field.email(
        required=True,
        help_text="We'll send you a one-time login code.",
    )
    next = Field.hidden(initial=lambda request, **_: _safe(request.GET.get('next')))

    class Meta:
        title = 'Sign in'
        actions__submit__post_handler = _request_code_handler
        actions__submit__display_name = 'Send code'
        actions__register = Action(
            display_name='No account? Register',
            attrs__href='/register/',
        )


def _verify_code_handler(form, **_):
    if not form.is_valid():
        return None
    request = form.get_request()
    email = (form.fields.email.value or '').strip().lower()
    code = form.fields.code.value or ''
    next_url = _safe(form.fields.next.value)

    user = User.objects.filter(email__iexact=email).first()
    if user and user.login_code_is_valid(code):
        user.clear_login_code()
        login(request, user)
        messages.success(request, f'Welcome, {user}!')
        return HttpResponseRedirect(next_url)

    messages.error(request, 'That code is invalid or expired.')
    return None


class LoginCodeForm(Form):
    email = Field.hidden(initial=lambda request, **_: request.GET.get('email', ''))
    next = Field.hidden(initial=lambda request, **_: _safe(request.GET.get('next')))
    code = Field(
        required=True,
        display_name='Login code',
        help_text=lambda request, **_: f"Enter the 6-digit code sent to {request.GET.get('email', 'your email')}.",
    )

    class Meta:
        title = 'Enter your code'
        actions__submit__post_handler = _verify_code_handler
        actions__submit__display_name = 'Sign in'


def _staff_login_handler(form, **_):
    if not form.is_valid():
        return None
    request = form.get_request()
    email = (form.fields.email.value or '').strip().lower()
    password = form.fields.password.value or ''
    next_url = _safe(form.fields.next.value)

    user = authenticate(request, username=email, password=password)
    if user is not None and user.is_staff:
        login(request, user)
        messages.success(request, f'Welcome, {user}!')
        return HttpResponseRedirect(next_url)

    messages.error(request, 'Invalid email or password.')
    return None


class StaffLoginForm(Form):
    email = Field.email(required=True, display_name='Email')
    password = Field.password(required=True)
    next = Field.hidden(initial=lambda request, **_: _safe(request.GET.get('next')))

    class Meta:
        title = 'Staff sign in'
        actions__submit__post_handler = _staff_login_handler
        actions__submit__display_name = 'Sign in'


def logout_view(request):
    logout(request)
    messages.success(request, 'Signed out.')
    return redirect('/')
