from datetime import date

from django.db import models


class RentalItem(models.Model):
    """A piece of gear available to rent (guitar, amp, speaker, PA, ...)."""

    CATEGORY_GUITAR = 'guitar'
    CATEGORY_AMP = 'amp'
    CATEGORY_SPEAKER = 'speaker'
    CATEGORY_PA = 'pa'
    CATEGORY_DJ = 'dj'
    CATEGORY_OTHER = 'other'
    CATEGORY_CHOICES = [
        (CATEGORY_GUITAR, 'Guitar / bass'),
        (CATEGORY_AMP, 'Amplifier'),
        (CATEGORY_SPEAKER, 'Speaker'),
        (CATEGORY_PA, 'PA system'),
        (CATEGORY_DJ, 'DJ gear'),
        (CATEGORY_OTHER, 'Other'),
    ]

    STATUS_AVAILABLE = 'available'
    STATUS_RENTED = 'rented'
    STATUS_MAINTENANCE = 'maintenance'
    STATUS_RETIRED = 'retired'
    STATUS_CHOICES = [
        (STATUS_AVAILABLE, 'Available'),
        (STATUS_RENTED, 'Rented out'),
        (STATUS_MAINTENANCE, 'In maintenance'),
        (STATUS_RETIRED, 'Retired'),
    ]

    name = models.CharField(max_length=255)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default=CATEGORY_OTHER)
    serial_number = models.CharField(max_length=128, blank=True)
    daily_rate = models.DecimalField(max_digits=8, decimal_places=2)
    deposit = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_AVAILABLE)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ('category', 'name')

    def __str__(self):
        return self.name


class RentalAgreement(models.Model):
    STATUS_RESERVED = 'reserved'
    STATUS_ACTIVE = 'active'
    STATUS_RETURNED = 'returned'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_RESERVED, 'Reserved'),
        (STATUS_ACTIVE, 'Active'),
        (STATUS_RETURNED, 'Returned'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    customer = models.ForeignKey('core.Customer', on_delete=models.PROTECT, related_name='rentals')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_RESERVED)
    payment_method = models.CharField(max_length=20, blank=True)

    start_date = models.DateField(default=date.today)
    expected_return_date = models.DateField()
    returned_date = models.DateField(null=True, blank=True)

    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created',)

    def __str__(self):
        return f'Rental #{self.pk} – {self.customer}'

    @property
    def is_overdue(self):
        return self.status == self.STATUS_ACTIVE and self.expected_return_date < date.today()

    @property
    def total(self):
        return sum((line.line_total for line in self.lines.all()), 0)


class RentalLine(models.Model):
    agreement = models.ForeignKey(RentalAgreement, on_delete=models.CASCADE, related_name='lines')
    item = models.ForeignKey(RentalItem, on_delete=models.PROTECT, related_name='rental_lines')
    days = models.IntegerField(default=1)
    daily_rate = models.DecimalField(max_digits=8, decimal_places=2)

    def __str__(self):
        return f'{self.item} ({self.days} days)'

    @property
    def line_total(self):
        return self.days * self.daily_rate
