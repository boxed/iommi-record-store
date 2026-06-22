"""Populate the database with demo data for both sites.

    ./manage.py seed_demo

Idempotent-ish: clears the domain tables then recreates a consistent dataset,
including past sales (so reorder recommendations have something to chew on),
reseller catalogues, customers (individuals + an invoiced company), and rentals.
"""

import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from catalog.models import Artist, Genre, Label, Record
from core.models import Customer, User
from purchasing.models import PurchaseOrder, PurchaseOrderLine, Reseller, ResellerProduct
from purchasing.services import sync_all_resellers
from rentals.models import RentalAgreement, RentalItem, RentalLine
from sales.models import Order, OrderLine

RECORDS = [
    # (artist, title, genre, format, year, price, stock, threshold)
    ('Miles Davis', 'Kind of Blue', 'Jazz', Record.FORMAT_LP, 1959, 349, 8, 3),
    ('John Coltrane', 'A Love Supreme', 'Jazz', Record.FORMAT_LP, 1965, 329, 2, 3),
    ('Fleetwood Mac', 'Rumours', 'Rock', Record.FORMAT_LP, 1977, 299, 1, 4),
    ('Pink Floyd', 'The Dark Side of the Moon', 'Rock', Record.FORMAT_LP, 1973, 379, 12, 4),
    ('Daft Punk', 'Discovery', 'Electronic', Record.FORMAT_LP, 2001, 359, 0, 3),
    ('Aphex Twin', 'Selected Ambient Works 85-92', 'Electronic', Record.FORMAT_CD, 1992, 199, 5, 2),
    ('Kendrick Lamar', 'To Pimp a Butterfly', 'Hip-Hop', Record.FORMAT_LP, 2015, 389, 3, 3),
    ('A Tribe Called Quest', 'The Low End Theory', 'Hip-Hop', Record.FORMAT_LP, 1991, 319, 6, 3),
    ('Nina Simone', 'I Put a Spell on You', 'Soul', Record.FORMAT_LP, 1965, 289, 2, 3),
    ('Marvin Gaye', "What's Going On", 'Soul', Record.FORMAT_LP, 1971, 309, 9, 4),
    ('Radiohead', 'OK Computer', 'Rock', Record.FORMAT_CD, 1997, 219, 4, 3),
    ('The Cure', 'Disintegration', 'Rock', Record.FORMAT_CASSETTE, 1989, 149, 1, 3),
    ('Burial', 'Untrue', 'Electronic', Record.FORMAT_LP, 2007, 369, 2, 3),
    ('Joni Mitchell', 'Blue', 'Folk', Record.FORMAT_LP, 1971, 299, 7, 3),
    ('David Bowie', 'Hunky Dory', 'Rock', Record.FORMAT_7, 1971, 129, 0, 2),
]

GEAR = [
    ('Fender Stratocaster', RentalItem.CATEGORY_GUITAR, 'FS-2210', 250, 2000),
    ('Gibson Les Paul', RentalItem.CATEGORY_GUITAR, 'GLP-7781', 300, 2500),
    ('Fender Bassman amp', RentalItem.CATEGORY_AMP, 'FB-0093', 200, 1500),
    ('JBL EON615 speaker', RentalItem.CATEGORY_SPEAKER, 'JBL-6150', 180, 1000),
    ('QSC K12.2 speaker', RentalItem.CATEGORY_SPEAKER, 'QSC-1220', 220, 1200),
    ('Full PA system (2x speaker + mixer)', RentalItem.CATEGORY_PA, 'PA-FULL-1', 750, 5000),
    ('Pioneer DJ controller', RentalItem.CATEGORY_DJ, 'PDJ-400', 400, 3000),
]


class Command(BaseCommand):
    help = 'Load demo data for the record store example.'

    def handle(self, *args, **options):
        rng = random.Random(42)
        self.stdout.write('Clearing existing data...')
        for model in [
            RentalLine, RentalAgreement, RentalItem,
            PurchaseOrderLine, PurchaseOrder, ResellerProduct, Reseller,
            OrderLine, Order, Record, Artist, Genre, Label,
        ]:
            model.objects.all().delete()
        Customer.objects.all().delete()
        User.objects.filter(is_superuser=False).delete()

        # --- catalogue ---
        self.stdout.write('Creating catalogue...')
        labels = [Label.objects.create(name=n) for n in ['Blue Note', 'Columbia', 'Warp', 'Reprise']]
        genres = {}
        artists = {}
        records = []
        for i, (artist_name, title, genre_name, fmt, year, price, stock, threshold) in enumerate(RECORDS):
            genre = genres.get(genre_name) or genres.setdefault(genre_name, Genre.objects.create(name=genre_name))
            artist = artists.get(artist_name) or artists.setdefault(artist_name, Artist.objects.create(name=artist_name))
            record = Record.objects.create(
                title=title, artist=artist, genre=genre, label=rng.choice(labels),
                record_format=fmt, release_year=year,
                barcode=f'BC{1000 + i}',
                price=Decimal(price), cost=Decimal(price) * Decimal('0.6'),
                stock_quantity=stock, reorder_threshold=threshold,
                description=f'{title} by {artist_name}. A staff favourite.',
            )
            records.append(record)

        # --- customers + users ---
        self.stdout.write('Creating customers...')
        individuals = []
        for name, email in [('Alice Andersson', 'alice@example.com'), ('Bob Bergström', 'bob@example.com')]:
            c = Customer.objects.create(
                kind=Customer.KIND_INDIVIDUAL, name=name, email=email,
                payment_method=Customer.PAYMENT_PREPAID,
                shipping_address='Vinylgatan 1\n111 22 Stockholm',
            )
            User.objects.create(email=email, name=name, customer=c)
            individuals.append(c)

        company = Customer.objects.create(
            kind=Customer.KIND_COMPANY, name='Clubhouse Bar AB', email='orders@clubhouse.example',
            organization_number='556677-8899', payment_method=Customer.PAYMENT_INVOICE,
            invoice_terms_days=30, billing_address='Krogvägen 9\n113 30 Stockholm',
        )
        User.objects.create(email='orders@clubhouse.example', name='Clubhouse Bar AB', customer=company)
        customers = individuals + [company]

        # --- staff user for the internal site (email + password login) ---
        staff, _ = User.objects.get_or_create(
            email='staff@records.example',
            defaults=dict(name='Sam Staff', is_staff=True),
        )
        staff.is_staff = True
        staff.set_password('staff')
        staff.save()

        # --- past + in-progress orders (drives reorder recommendations) ---
        self.stdout.write('Creating orders...')
        now = timezone.now()
        for _ in range(25):
            customer = rng.choice(customers)
            order = Order.objects.create(customer=customer)
            chosen = rng.sample(records, rng.randint(1, 3))
            for record in chosen:
                OrderLine.objects.create(
                    order=order, record=record,
                    quantity=rng.randint(1, 3), unit_price=record.price,
                )
            days_ago = rng.randint(1, 80)
            order.placed_at = now - timedelta(days=days_ago)
            order.payment_method = customer.payment_method
            order.status = Order.STATUS_COMPLETED if days_ago > 10 else rng.choice(
                [Order.STATUS_PAID, Order.STATUS_SHIPPED, Order.STATUS_PLACED]
            )
            order.save()

        # Give Alice a live cart too.
        cart = Order.objects.create(customer=individuals[0], status=Order.STATUS_CART)
        OrderLine.objects.create(order=cart, record=records[3], quantity=1, unit_price=records[3].price)

        # --- resellers + catalogues ---
        self.stdout.write('Creating resellers and syncing catalogues...')
        Reseller.objects.create(name='Nordic Vinyl Distribution', api_slug='nordic-vinyl', contact_email='sales@nvd.example', lead_time_days=5)
        Reseller.objects.create(name='Global Groove Wholesale', api_slug='global-groove', contact_email='hello@ggw.example', lead_time_days=10)
        synced = sync_all_resellers()

        # A draft purchase order for the most depleted record.
        reseller = Reseller.objects.first()
        po = PurchaseOrder.objects.create(reseller=reseller, note='Restock fast movers')
        for record in records[:2]:
            PurchaseOrderLine.objects.create(
                purchase_order=po, record=record, quantity=10,
                unit_cost=record.cost,
            )

        # --- rentals ---
        self.stdout.write('Creating rental gear and an agreement...')
        gear = []
        for name, category, serial, rate, deposit in GEAR:
            gear.append(RentalItem.objects.create(
                name=name, category=category, serial_number=serial,
                daily_rate=Decimal(rate), deposit=Decimal(deposit),
            ))
        agreement = RentalAgreement.objects.create(
            customer=company, status=RentalAgreement.STATUS_ACTIVE,
            payment_method=Customer.PAYMENT_INVOICE,
            start_date=(now - timedelta(days=2)).date(),
            expected_return_date=(now + timedelta(days=3)).date(),
        )
        for item in gear[:3]:
            RentalLine.objects.create(agreement=agreement, item=item, days=5, daily_rate=item.daily_rate)
            item.status = RentalItem.STATUS_RENTED
            item.save()

        self.stdout.write(self.style.SUCCESS(
            f'Done. {Record.objects.count()} records, {Order.objects.placed().count()} placed orders, '
            f'{sum(synced.values())} reseller products.'
        ))
        self.stdout.write('Log in to the storefront as alice@example.com (individual) or '
                          'orders@clubhouse.example (company/invoice).')
        self.stdout.write('Storefront uses magic-link login; codes print to this console '
                          '(and show in DEBUG flash messages).')
        self.stdout.write('Log in to the internal site as staff@records.example / password "staff".')
