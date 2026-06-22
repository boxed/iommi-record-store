from django.contrib import messages
from django.db import models
from django.shortcuts import get_object_or_404, redirect, render

from catalog.models import Record
from core.auth import send_login_code
from core.models import Customer, User
from record_store.iommi import Action, Column, Form, Page, Table, html
from rentals.models import RentalItem
from sales import services as cart_services
from sales.models import Order, OrderLine


def current_customer(request):
    if request.user.is_authenticated:
        return request.user.customer
    return None


def require_customer(request):
    """Return the customer or a redirect response to log in."""
    customer = current_customer(request)
    if customer is None:
        messages.info(request, "Please sign in to continue.")
        return None
    return customer


def home(request):
    featured = list(Record.objects.in_stock().select_related("artist", "genre")[:8])
    return render(
        request,
        "store/home.html",
        {"featured": featured, "title": "Groove Cellar"},
    )


class StorePage(Page):
    class Meta:
        title = "Browse records"

    intro = html.p(
        "Everything currently in stock. Filter and sort to your heart’s content."
    )

    records = Table(
        auto__model=Record,
        auto__include=[
            "title",
            "artist",
            "genre",
            "record_format",
            "release_year",
            "price",
        ],
        rows=lambda **_: Record.objects.in_stock().select_related("artist", "genre"),
        page_size=24,
        columns__title__cell__url=lambda row, **_: f"/store/{row.pk}/",
        columns__artist__filter__include=True,
        columns__genre__filter__include=True,
        columns__record_format__filter__include=True,
        columns__price__cell__format=lambda value, **_: f"{value} kr",
        columns__buy=Column(
            attr=None,
            display_name="",
            cell__value="Add to cart",
            cell__url=lambda row, **_: f"/store/{row.pk}/add/",
            cell__attrs__class={
                "btn": True,
                "btn-sm": True,
                "btn-outline-primary": True,
            },
            sortable=False,
        ),
    )


def record_detail(request, pk):
    record = get_object_or_404(
        Record.objects.select_related("artist", "genre", "label"), pk=pk
    )
    return render(request, "store/record_detail.html", {"record": record})


def add_to_cart(request, pk):
    record = get_object_or_404(Record, pk=pk)
    customer = current_customer(request)
    if customer is None:
        return redirect(f"/login/?next=/store/{pk}/")
    cart_services.add_to_cart(customer, record)
    messages.success(request, f"Added “{record.title}” to your cart.")
    return redirect("/cart/")


def remove_from_cart(request, line_pk):
    customer = current_customer(request)
    if customer is None:
        return redirect("/login/")
    cart = cart_services.get_cart(customer)
    if cart:
        cart.lines.filter(pk=line_pk).delete()
        messages.success(request, "Removed from cart.")
    return redirect("/cart/")


def checkout_handler(request, **_):
    customer = current_customer(request)
    cart = cart_services.get_cart(customer) if customer else None
    if not cart or not cart.lines.exists():
        messages.info(request, "Your cart is empty.")
        return redirect("/store/")
    cart_services.checkout(cart)
    if customer.pays_by_invoice:
        messages.success(
            request, "Order placed. We’ll send an invoice to your company."
        )
    else:
        messages.success(request, "Payment received. Thanks for your order!")
    return redirect("/account/")


def kr(value, **_):
    return f"{value} kr" if value is not None else ""


def _has_items(cart, **_):
    return bool(cart and cart.lines.exists())


class CartPage(Page):
    class Meta:
        title = "Your cart"

        @staticmethod
        def extra_params(request, **_):
            customer = current_customer(request)
            return dict(
                customer=customer,
                cart=cart_services.get_cart(customer) if customer else None,
            )

    lines = Table(
        auto__model=OrderLine,
        auto__include=["record", "quantity", "unit_price"],
        rows=lambda cart, **_: (
            cart.lines.select_related("record", "record__artist")
            if cart
            else OrderLine.objects.none()
        ),
        columns__unit_price__cell__format=kr,
        columns__line_total=Column.number(
            attr=None, cell__value=lambda row, **_: row.line_total, cell__format=kr
        ),
        columns__remove=Column(
            attr=None,
            display_name="",
            cell__value="Remove",
            cell__url=lambda row, **_: f"/cart/remove/{row.pk}/",
            sortable=False,
        ),
        empty_message="Your cart is empty.",
    )

    total = html.h4(
        children__text=lambda cart, **_: f"Total: {cart.total} kr",
        include=_has_items,
        attrs__class={"section_title": True},
    )

    note = html.p(
        children__text=lambda customer, **_: (
            f"As a company account you’ll be invoiced (net {customer.invoice_terms_days} days)."
            if customer and customer.pays_by_invoice
            else "You’ll be charged up front."
        ),
        include=_has_items,
    )

    checkout = Action.primary(
        post_handler=checkout_handler,
        display_name=lambda customer, **_: (
            "Place order (invoice me)"
            if customer and customer.pays_by_invoice
            else "Pay now"
        ),
        include=_has_items,
    )

    keep_shopping = html.a(
        "← Keep shopping",
        attrs__href="/store/",
        attrs__class={"btn": True, "btn-link": True},
    )


def cart_view(request):
    # Auth guard, then hand off to the iommi page.
    customer = current_customer(request)
    if customer is None:
        return redirect("/login/?next=/cart/")
    return CartPage().as_view()(request)


def register_post_handler(form, **_):
    if not form.is_valid():
        return None
    customer = Customer()
    form.apply(customer)
    # Optional text fields left blank come through as None; coerce to ''.
    for field in customer._meta.fields:
        if (
            isinstance(field, (models.CharField, models.TextField))
            and getattr(customer, field.attname) is None
        ):
            setattr(customer, field.attname, "")
    customer.save()
    user, _created = User.objects.get_or_create(
        email=customer.email, defaults=dict(name=customer.name, customer=customer)
    )
    user.customer = customer
    user.name = customer.name
    user.save()
    code = send_login_code(user)
    request = form.get_request()
    messages.success(
        request,
        "Account created! We emailed you a login code (check the server console).",
    )
    from django.conf import settings

    if settings.DEBUG:
        messages.info(request, f"DEBUG: your login code is {code}")
    from django.http import HttpResponseRedirect

    return HttpResponseRedirect(f"/login/code/?email={customer.email}&next=/account/")


register_form = Form.create(
    auto__model=Customer,
    title="Create an account",
    # Customers don't set their own invoice terms (or the created timestamp).
    auto__exclude=["invoice_terms_days", "created"],
    fields__organization_number__help_text="Companies only",
    fields__phone__parse_empty_string_as_none=False,
    fields__organization_number__parse_empty_string_as_none=False,
    fields__billing_address__parse_empty_string_as_none=False,
    fields__shipping_address__parse_empty_string_as_none=False,
    actions__submit__post_handler=register_post_handler,
    actions__submit__display_name="Create account",
)


class AccountPage(Page):
    class Meta:
        title = "My account"

        @staticmethod
        def extra_params(request, **_):
            return dict(customer=current_customer(request))

    greeting = html.p(
        children__text=lambda customer, **_: f"Signed in as {customer}."
        if customer
        else "Not signed in.",
    )

    in_progress_header = html.h2(
        "Orders in progress", attrs__class={"section_title": True}
    )
    in_progress = Table(
        auto__model=Order,
        auto__include=["pk", "status", "placed_at"],
        rows=lambda customer, **_: (
            customer.orders.in_progress().prefetch_related("lines")
            if customer
            else Order.objects.none()
        ),
        columns__pk__display_name="Order",
        columns__total=Column.number(
            attr=None, cell__value=lambda row, **_: f"{row.total} kr"
        ),
        empty_message="No orders in progress.",
    )

    history_header = html.h2("Purchase history", attrs__class={"section_title": True})
    history = Table(
        auto__model=Order,
        auto__include=["pk", "placed_at", "payment_method"],
        rows=lambda customer, **_: (
            customer.orders.completed().prefetch_related("lines")
            if customer
            else Order.objects.none()
        ),
        columns__pk__display_name="Order",
        columns__total=Column.number(
            attr=None, cell__value=lambda row, **_: f"{row.total} kr"
        ),
        empty_message="No past purchases yet.",
    )

    keep_shopping = html.a(
        "Keep shopping →",
        attrs__href="/store/",
        attrs__class={"btn": True, "btn-primary": True},
    )


class RentalsPage(Page):
    class Meta:
        title = "Rent music gear"

    intro = html.p(
        "Guitars, amps, speakers and full PA systems — by the day. Ask in store to book."
    )

    items = Table(
        auto__model=RentalItem,
        auto__include=["name", "category", "daily_rate", "deposit"],
        rows=lambda **_: RentalItem.objects.filter(status=RentalItem.STATUS_AVAILABLE),
        columns__category__filter__include=True,
        columns__daily_rate__cell__format=lambda value, **_: f"{value} kr/day",
        columns__deposit__cell__format=lambda value, **_: f"{value} kr",
        page_size=None,
    )
