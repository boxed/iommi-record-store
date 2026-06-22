from django.db import models


class Reseller(models.Model):
    """A bulk wholesaler we back-order stock from. Has a (fake) inventory API."""

    name = models.CharField(max_length=255, unique=True)
    api_slug = models.SlugField(max_length=64, unique=True, help_text='Identifies this reseller to the fake API client')
    contact_email = models.EmailField(blank=True)
    lead_time_days = models.IntegerField(default=7)

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name


class ResellerProduct(models.Model):
    """A line in a reseller's catalogue, as fetched from their (fake) API.

    Linked to one of our Records by barcode when possible so we know what we can
    back-order and at what wholesale price.
    """

    reseller = models.ForeignKey(Reseller, on_delete=models.CASCADE, related_name='products')
    record = models.ForeignKey(
        'catalog.Record', null=True, blank=True, on_delete=models.SET_NULL, related_name='reseller_products'
    )

    barcode = models.CharField(max_length=64, blank=True)
    title = models.CharField(max_length=255)
    artist_name = models.CharField(max_length=255)
    record_format = models.CharField(max_length=20, blank=True)

    wholesale_price = models.DecimalField(max_digits=8, decimal_places=2)
    available_quantity = models.IntegerField(default=0)

    last_synced = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('reseller__name', 'artist_name', 'title')
        unique_together = [('reseller', 'barcode')]

    def __str__(self):
        return f'{self.reseller}: {self.artist_name} – {self.title}'


class PurchaseOrder(models.Model):
    STATUS_DRAFT = 'draft'
    STATUS_SENT = 'sent'
    STATUS_RECEIVED = 'received'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_DRAFT, 'Draft'),
        (STATUS_SENT, 'Sent'),
        (STATUS_RECEIVED, 'Received'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    reseller = models.ForeignKey(Reseller, on_delete=models.PROTECT, related_name='purchase_orders')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    note = models.CharField(max_length=255, blank=True)

    created = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ('-created',)

    def __str__(self):
        return f'PO #{self.pk} – {self.reseller}'

    @property
    def total_cost(self):
        return sum((line.quantity * line.unit_cost for line in self.lines.all()), 0)


class PurchaseOrderLine(models.Model):
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='lines')
    record = models.ForeignKey('catalog.Record', on_delete=models.PROTECT, related_name='purchase_lines')
    quantity = models.IntegerField(default=1)
    unit_cost = models.DecimalField(max_digits=8, decimal_places=2)

    def __str__(self):
        return f'{self.quantity} × {self.record}'
