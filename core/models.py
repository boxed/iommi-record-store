from datetime import timedelta

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    """Email is the login identifier; there is no separate username."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError('Users must have an email address')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault('is_staff', False)
        extra.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault('is_staff', True)
        extra.setdefault('is_superuser', True)
        return self._create_user(email, password, **extra)


class Customer(models.Model):
    """A storefront account. Either a private person or a company we invoice."""

    KIND_INDIVIDUAL = 'individual'
    KIND_COMPANY = 'company'
    KIND_CHOICES = [
        (KIND_INDIVIDUAL, 'Individual'),
        (KIND_COMPANY, 'Company'),
    ]

    PAYMENT_PREPAID = 'prepaid'
    PAYMENT_INVOICE = 'invoice'
    PAYMENT_CHOICES = [
        (PAYMENT_PREPAID, 'Pay up front'),
        (PAYMENT_INVOICE, 'Invoice'),
    ]

    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default=KIND_INDIVIDUAL)
    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=64, blank=True)

    # Company-only.
    organization_number = models.CharField(max_length=64, blank=True)

    billing_address = models.TextField(blank=True)
    shipping_address = models.TextField(blank=True)

    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default=PAYMENT_PREPAID)
    invoice_terms_days = models.IntegerField(default=30)

    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name

    @property
    def is_company(self):
        return self.kind == self.KIND_COMPANY

    @property
    def pays_by_invoice(self):
        return self.payment_method == self.PAYMENT_INVOICE


class User(AbstractUser):
    """Login identity. Staff are internal employees; customers link to a Customer."""

    username = None
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=255, blank=True)

    customer = models.ForeignKey(
        Customer, null=True, blank=True, on_delete=models.CASCADE, related_name='users'
    )

    # Passwordless magic-link login.
    login_code = models.CharField(max_length=12, blank=True, default='')
    login_code_created = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        ordering = ('name', 'email')

    def __str__(self):
        return self.name or self.email

    def set_login_code(self, code):
        self.login_code = code
        self.login_code_created = timezone.now()
        self.save(update_fields=['login_code', 'login_code_created'])

    def login_code_is_valid(self, code):
        if not self.login_code or not self.login_code_created:
            return False
        if self.login_code != code.replace(' ', '').strip():
            return False
        return timezone.now() - self.login_code_created < timedelta(minutes=15)

    def clear_login_code(self):
        self.login_code = ''
        self.login_code_created = None
        self.save(update_fields=['login_code', 'login_code_created'])
