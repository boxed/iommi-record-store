from decimal import Decimal

from django.db import models
from django.db.models import F, Sum


class OrderQuerySet(models.QuerySet):
    def carts(self):
        return self.filter(status=Order.STATUS_CART)

    def placed(self):
        return self.exclude(status__in=[Order.STATUS_CART, Order.STATUS_CANCELLED])

    def in_progress(self):
        return self.filter(status__in=[Order.STATUS_PLACED, Order.STATUS_PAID, Order.STATUS_SHIPPED])

    def completed(self):
        return self.filter(status=Order.STATUS_COMPLETED)


class Order(models.Model):
    STATUS_CART = 'cart'
    STATUS_PLACED = 'placed'
    STATUS_PAID = 'paid'
    STATUS_SHIPPED = 'shipped'
    STATUS_COMPLETED = 'completed'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_CART, 'Cart'),
        (STATUS_PLACED, 'Placed'),
        (STATUS_PAID, 'Paid'),
        (STATUS_SHIPPED, 'Shipped'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    customer = models.ForeignKey('core.Customer', on_delete=models.PROTECT, related_name='orders')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_CART)

    # Snapshotted from the customer at checkout so history stays correct.
    payment_method = models.CharField(max_length=20, blank=True)

    created = models.DateTimeField(auto_now_add=True)
    placed_at = models.DateTimeField(null=True, blank=True)

    objects = OrderQuerySet.as_manager()

    class Meta:
        ordering = ('-created',)

    def __str__(self):
        return f'Order #{self.pk} – {self.customer}'

    @property
    def total(self):
        agg = self.lines.aggregate(t=Sum(F('quantity') * F('unit_price')))
        return agg['t'] or Decimal('0')

    @property
    def item_count(self):
        return self.lines.aggregate(n=Sum('quantity'))['n'] or 0

    @property
    def is_invoiced(self):
        return self.payment_method == 'invoice'


class OrderLine(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='lines')
    record = models.ForeignKey('catalog.Record', on_delete=models.PROTECT, related_name='order_lines')
    quantity = models.IntegerField(default=1)
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        unique_together = [('order', 'record')]

    def __str__(self):
        return f'{self.quantity} × {self.record}'

    @property
    def line_total(self):
        return self.quantity * self.unit_price
