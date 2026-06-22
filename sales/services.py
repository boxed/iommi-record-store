"""Cart and checkout logic shared by the storefront views."""

from django.db import transaction
from django.utils import timezone

from .models import Order, OrderLine


def get_cart(customer):
    return Order.objects.carts().filter(customer=customer).first()


def get_or_create_cart(customer):
    cart = get_cart(customer)
    if cart is None:
        cart = Order.objects.create(customer=customer, status=Order.STATUS_CART)
    return cart


def add_to_cart(customer, record, quantity=1):
    cart = get_or_create_cart(customer)
    line, created = OrderLine.objects.get_or_create(
        order=cart, record=record, defaults=dict(quantity=quantity, unit_price=record.price)
    )
    if not created:
        line.quantity += quantity
        line.save(update_fields=['quantity'])
    return cart


@transaction.atomic
def checkout(cart):
    """Place the cart: decrement stock, set status, snapshot payment method.

    Company customers on invoice terms are 'placed' (we invoice later); everyone
    else is charged up front and marked 'paid'.
    """
    customer = cart.customer
    cart.payment_method = customer.payment_method
    cart.placed_at = timezone.now()

    if customer.pays_by_invoice:
        cart.status = Order.STATUS_PLACED
    else:
        cart.status = Order.STATUS_PAID

    for line in cart.lines.select_related('record'):
        record = line.record
        record.stock_quantity = max(record.stock_quantity - line.quantity, 0)
        record.save(update_fields=['stock_quantity'])

    cart.save(update_fields=['payment_method', 'placed_at', 'status'])
    return cart
