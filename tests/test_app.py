"""End-to-end smoke + flow tests for both sites. Run with: pytest"""

import pytest
from django.core.management import call_command
from django.test import Client

from catalog.models import Artist, Record
from core.models import Customer, User
from purchasing.models import PurchaseOrder, ResellerProduct
from rentals.models import RentalItem
from sales.models import Order

STORE = 'store.localhost'
INTERNAL = 'internal.localhost'


@pytest.fixture
def demo(db):
    call_command('seed_demo')


@pytest.fixture
def staff(demo):
    return User.objects.get(email='staff@records.example')


@pytest.fixture
def alice(demo):
    return User.objects.get(email='alice@example.com')


# --------------------------------------------------------------------------- #
# page rendering
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize('url', ['/', '/store/', '/register/', '/rentals/', '/login/'])
def test_storefront_pages_render_anonymously(demo, url):
    assert Client().get(url, HTTP_HOST=STORE).status_code == 200


def test_storefront_record_detail_renders(demo):
    record = Record.objects.first()
    assert Client().get(f'/store/{record.pk}/', HTTP_HOST=STORE).status_code == 200


def test_internal_requires_staff_login(demo):
    resp = Client().get('/inventory/', HTTP_HOST=INTERNAL)
    assert resp.status_code == 302
    assert resp.url.startswith('/login/')


def test_internal_login_page_has_no_main_menu(demo):
    html = Client().get('/login/', HTTP_HOST=INTERNAL).content.decode()
    assert 'class="main_menu"' not in html
    assert 'store_topbar' not in html  # nor the storefront nav


def test_staff_pages_show_main_menu(staff):
    c = Client()
    c.force_login(staff)
    html = c.get('/inventory/', HTTP_HOST=INTERNAL).content.decode()
    assert 'class="main_menu"' in html


@pytest.mark.parametrize('url', [
    '/', '/inventory/', '/inventory/new/', '/sales/', '/customers/',
    '/purchasing/', '/purchasing/resellers/', '/purchasing/orders/', '/purchasing/orders/new/',
    '/rentals/', '/rentals/gear/', '/rentals/gear/new/',
])
def test_internal_pages_render_for_staff(staff, url):
    c = Client()
    c.force_login(staff)
    assert c.get(url, HTTP_HOST=INTERNAL).status_code == 200


def test_internal_detail_pages_render_for_staff(staff):
    c = Client()
    c.force_login(staff)
    record = Record.objects.first()
    po = PurchaseOrder.objects.first()
    gear = RentalItem.objects.first()
    assert c.get(f'/inventory/{record.pk}/edit/', HTTP_HOST=INTERNAL).status_code == 200
    assert c.get(f'/purchasing/orders/{po.pk}/', HTTP_HOST=INTERNAL).status_code == 200
    assert c.get(f'/rentals/gear/{gear.pk}/edit/', HTTP_HOST=INTERNAL).status_code == 200


# --------------------------------------------------------------------------- #
# auth
# --------------------------------------------------------------------------- #
def test_magic_link_login_is_single_use(alice):
    c = Client()
    c.post('/login/', data={'email': alice.email, 'next': '/account/', '-submit': ''}, HTTP_HOST=STORE)
    alice.refresh_from_db()
    assert alice.login_code

    resp = c.post('/login/code/', data={'email': alice.email, 'code': alice.login_code, 'next': '/account/', '-submit': ''}, HTTP_HOST=STORE)
    assert resp.status_code == 302 and resp.url == '/account/'
    assert c.get('/account/', HTTP_HOST=STORE).status_code == 200

    alice.refresh_from_db()
    assert not alice.login_code  # cleared after use


def test_invalid_login_code_rejected(alice):
    c = Client()
    c.post('/login/', data={'email': alice.email, '-submit': ''}, HTTP_HOST=STORE)
    resp = c.post('/login/code/', data={'email': alice.email, 'code': '000000', '-submit': ''}, HTTP_HOST=STORE)
    assert resp.status_code == 200  # re-render, not logged in


def test_internal_password_login(staff):
    c = Client()
    resp = c.post('/login/', data={'email': staff.email, 'password': 'staff', 'next': '/inventory/', '-submit': ''}, HTTP_HOST=INTERNAL)
    assert resp.status_code == 302 and resp.url == '/inventory/'
    assert c.get('/inventory/', HTTP_HOST=INTERNAL).status_code == 200  # now authenticated


def test_internal_login_rejects_bad_password(staff):
    c = Client()
    resp = c.post('/login/', data={'email': staff.email, 'password': 'wrong', '-submit': ''}, HTTP_HOST=INTERNAL)
    assert resp.status_code == 200  # re-render, not logged in
    assert c.get('/inventory/', HTTP_HOST=INTERNAL).status_code == 302  # still gated


def test_internal_login_rejects_non_staff_customer(alice):
    # A customer with a usable password still can't get into the back-office.
    alice.set_password('hunter2')
    alice.save()
    c = Client()
    resp = c.post('/login/', data={'email': alice.email, 'password': 'hunter2', '-submit': ''}, HTTP_HOST=INTERNAL)
    assert resp.status_code == 200  # rejected (not staff)
    assert c.get('/inventory/', HTTP_HOST=INTERNAL).status_code == 302


# --------------------------------------------------------------------------- #
# storefront flows
# --------------------------------------------------------------------------- #
def test_registration_creates_customer_and_user(demo):
    resp = Client().post('/register/', data={
        'kind': Customer.KIND_INDIVIDUAL, 'name': 'Test Buyer', 'email': 'tb@example.com',
        'phone': '', 'organization_number': '', 'billing_address': '', 'shipping_address': '',
        'payment_method': Customer.PAYMENT_PREPAID, '-submit': '',
    }, HTTP_HOST=STORE)
    assert resp.status_code in (200, 302)
    assert Customer.objects.filter(email='tb@example.com').exists()
    assert User.objects.filter(email='tb@example.com').exists()


def test_cart_page_renders_with_lines_and_checkout(alice):
    c = Client()
    c.force_login(alice)
    resp = c.get('/cart/', HTTP_HOST=STORE)
    assert resp.status_code == 200
    html = resp.content.decode()
    line = alice.customer.orders.carts().first().lines.first()
    assert line.record.title in html        # the cart line renders
    assert 'Pay now' in html                # individual -> charged up front
    assert 'Total:' in html


def test_anonymous_cart_redirects_to_login(demo):
    resp = Client().get('/cart/', HTTP_HOST=STORE)
    assert resp.status_code == 302 and resp.url.startswith('/login/')


def test_account_page_lists_orders(alice):
    # Place alice's seeded cart so she has an in-progress order, then view it.
    from sales import services
    services.checkout(alice.customer.orders.carts().first())
    html = _staff_or_self(alice).get('/account/', HTTP_HOST=STORE).content.decode()
    assert 'No orders in progress.' not in html  # the in-progress table renders its row


def test_reorder_page_lists_recommendations(staff):
    c = Client()
    c.force_login(staff)
    html = c.get('/purchasing/', HTTP_HOST=INTERNAL).content.decode()
    # seed has several records at/below threshold, so the table must render rows
    assert '<table' in html
    assert 'Nothing needs reordering right now.' not in html


def _staff_or_self(user):
    c = Client()
    c.force_login(user)
    return c


def test_checkout_places_order_and_decrements_stock(alice):
    cart = alice.customer.orders.carts().first()
    line = cart.lines.first()
    record = line.record
    before = record.stock_quantity

    c = Client()
    c.force_login(alice)
    resp = c.post('/cart/', data={'-checkout': ''}, HTTP_HOST=STORE)
    assert resp.status_code == 302

    cart.refresh_from_db()
    record.refresh_from_db()
    assert cart.status == Order.STATUS_PAID
    assert record.stock_quantity == before - line.quantity


def test_company_customer_is_invoiced_not_charged(demo):
    company = Customer.objects.get(kind=Customer.KIND_COMPANY)
    record = Record.objects.in_stock().first()
    from sales import services
    cart = services.add_to_cart(company, record)
    services.checkout(cart)
    cart.refresh_from_db()
    assert cart.status == Order.STATUS_PLACED  # awaiting invoice, not paid
    assert cart.payment_method == Customer.PAYMENT_INVOICE


# --------------------------------------------------------------------------- #
# internal flows
# --------------------------------------------------------------------------- #
def test_record_create_form_saves(staff):
    artist = Artist.objects.first()
    before = Record.objects.count()
    c = Client()
    c.force_login(staff)
    resp = c.post('/inventory/new/', data={
        'title': 'New LP', 'artist': str(artist.pk), 'genre': '', 'label': '',
        'record_format': Record.FORMAT_LP, 'release_year': '', 'barcode': '', 'description': '',
        'price': '199', 'cost': '120', 'stock_quantity': '5', 'reorder_threshold': '2',
        'is_active': 'true', '-submit': '',
    }, HTTP_HOST=INTERNAL)
    assert resp.status_code in (200, 302)
    assert Record.objects.count() == before + 1


def test_reseller_sync_action_imports_products(staff):
    ResellerProduct.objects.all().delete()
    c = Client()
    c.force_login(staff)
    c.post('/purchasing/', data={'-sync': ''}, HTTP_HOST=INTERNAL)
    assert ResellerProduct.objects.exists()


# --------------------------------------------------------------------------- #
# business logic
# --------------------------------------------------------------------------- #
def test_reorder_recommendations_flag_low_stock(demo):
    from purchasing.services import reorder_recommendations
    recs = reorder_recommendations()
    assert recs, 'expected some records to need reordering'
    for rec in recs:
        assert rec.stock_quantity <= rec.reorder_threshold
        assert rec.recommended_quantity >= 1
