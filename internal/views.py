from django.template import Template

from catalog.models import Record
from core.models import Customer
from purchasing import services as purchasing_services
from purchasing.models import PurchaseOrder, PurchaseOrderLine, ResellerProduct
from record_store.iommi import Action, Column, Form, Page, Table, html
from rentals.models import RentalAgreement, RentalItem
from sales.models import Order


def money(value, **_):
    return f"{value} kr" if value is not None else ""


class DashboardPage(Page):
    class Meta:
        title = "Dashboard"

        @staticmethod
        def extra_params(**_):
            return dict(
                cards=[
                    dict(
                        label="Records in catalogue",
                        count=Record.objects.filter(is_active=True).count(),
                        url="/inventory/",
                    ),
                    dict(
                        label="Need reorder",
                        count=Record.objects.needs_reorder().count(),
                        url="/purchasing/",
                    ),
                    dict(
                        label="Orders in progress",
                        count=Order.objects.in_progress().count(),
                        url="/sales/",
                    ),
                    dict(
                        label="Active rentals",
                        count=RentalAgreement.objects.filter(
                            status=RentalAgreement.STATUS_ACTIVE
                        ).count(),
                        url="/rentals/",
                    ),
                    dict(
                        label="Customers",
                        count=Customer.objects.count(),
                        url="/customers/",
                    ),
                ]
            )

    # language=html
    grid = html.div(
        template=Template(
            """
            <div class="dashboard_cards">
                {% for card in cards %}
                    <a class="dashboard_card" href="{{ card.url }}">
                        <div class="num">{{ card.count }}</div>
                        <div class="label">{{ card.label }}</div>
                    </a>
                {% endfor %}
            </div>
            """
        )
    )


inventory = Table(
    auto__model=Record,
    auto__include=[
        "title",
        "artist",
        "genre",
        "record_format",
        "price",
        "cost",
        "stock_quantity",
        "reorder_threshold",
        "is_active",
    ],
    rows=lambda **_: Record.objects.select_related("artist", "genre"),
    columns__artist__filter__include=True,
    columns__genre__filter__include=True,
    columns__record_format__filter__include=True,
    columns__is_active__filter__include=True,
    columns__stock_quantity__cell__attrs__class={
        "table-warning": lambda row, **_: row.needs_reorder
    },
    columns__edit=Column.edit(cell__url=lambda row, **_: f"/inventory/{row.pk}/edit/"),
    actions__new=Action(display_name="New record", attrs__href="/inventory/new/"),
    page_size=50,
)

record_create = Form.create(
    auto__model=Record,
    auto__exclude=["created"],
    extra__redirect_to="/inventory/",
)

record_edit = Form.edit(
    auto__model=Record,
    instance=lambda record, **_: record,
    auto__exclude=["created"],
    extra__redirect_to="/inventory/",
)

sales = Table(
    auto__model=Order,
    auto__include=["pk", "customer", "status", "payment_method", "placed_at"],
    rows=lambda **_: Order.objects.placed()
    .select_related("customer")
    .prefetch_related("lines"),
    columns__pk__display_name="Order",
    columns__status__filter__include=True,
    columns__customer__filter__include=True,
    columns__items=Column.number(
        attr=None, cell__value=lambda row, **_: row.item_count
    ),
    columns__total=Column.number(
        attr=None, cell__value=lambda row, **_: row.total, cell__format=money
    ),
    page_size=50,
)

customers = Table(
    auto__model=Customer,
    auto__include=[
        "name",
        "kind",
        "email",
        "phone",
        "payment_method",
        "organization_number",
    ],
    columns__kind__filter__include=True,
    columns__payment_method__filter__include=True,
    columns__edit=Column.edit(cell__url=lambda row, **_: f"/customers/{row.pk}/edit/"),
    page_size=50,
)

customer_edit = Form.edit(
    auto__model=Customer,
    instance=lambda customer, **_: customer,
    auto__exclude=["created"],
    extra__redirect_to="/customers/",
)


def sync_resellers_handler(request, **_):
    from django.contrib import messages
    from django.http import HttpResponseRedirect

    result = purchasing_services.sync_all_resellers()
    total = sum(result.values())
    messages.success(
        request, f"Synced {total} products from {len(result)} reseller(s)."
    )
    return HttpResponseRedirect("/purchasing/")


class ReorderPage(Page):
    class Meta:
        title = "Reorder recommendations"

        @staticmethod
        def extra_params(**_):
            return dict(recommendations=purchasing_services.reorder_recommendations())

    sync = Action.button(
        display_name="Sync reseller catalogues",
        post_handler=sync_resellers_handler,
    )

    intro = html.p(
        "Recommended back-orders based on the last 90 days of sales versus current stock."
    )

    recommendations = Table(
        rows=lambda recommendations, **_: recommendations,
        sortable=False,
        columns=dict(
            record=Column(cell__value=lambda row, **_: str(row.record)),
            sold_recently=Column.number(
                display_name="Sold (90d)",
                cell__value=lambda row, **_: row.sold_recently,
            ),
            stock_quantity=Column.number(
                display_name="In stock", cell__value=lambda row, **_: row.stock_quantity
            ),
            recommended_quantity=Column.number(
                display_name="Reorder",
                cell__value=lambda row, **_: row.recommended_quantity,
            ),
            best_offer=Column(
                display_name="Best reseller",
                cell__value=lambda row, **_: row.best_offer.reseller
                if row.best_offer
                else "—",
            ),
            wholesale=Column.number(
                display_name="Wholesale",
                cell__value=lambda row, **_: row.best_offer.wholesale_price
                if row.best_offer
                else None,
                cell__format=money,
            ),
            estimated_cost=Column.number(
                display_name="Est. cost",
                cell__value=lambda row, **_: row.estimated_cost,
                cell__format=money,
            ),
        ),
        empty_message="Nothing needs reordering right now.",
    )


class ResellerInventoryPage(Page):
    class Meta:
        title = "Reseller catalogues"

    intro = html.p(
        "What each wholesaler currently has available to back-order (fetched from their API)."
    )

    products = Table(
        auto__model=ResellerProduct,
        auto__include=[
            "reseller",
            "artist_name",
            "title",
            "record_format",
            "wholesale_price",
            "available_quantity",
            "record",
        ],
        rows=lambda **_: ResellerProduct.objects.select_related("reseller", "record"),
        columns__reseller__filter__include=True,
        columns__wholesale_price__cell__format=money,
        columns__record__display_name="Matched record",
        page_size=50,
    )


purchase_orders = Table(
    auto__model=PurchaseOrder,
    auto__include=["pk", "reseller", "status", "note", "created"],
    rows=lambda **_: PurchaseOrder.objects.select_related("reseller").prefetch_related(
        "lines"
    ),
    columns__pk__display_name="PO",
    columns__status__filter__include=True,
    columns__reseller__filter__include=True,
    columns__total=Column.number(
        attr=None, cell__value=lambda row, **_: row.total_cost, cell__format=money
    ),
    columns__open=Column(
        attr=None,
        display_name="",
        cell__value="Open",
        cell__url=lambda row, **_: f"/purchasing/orders/{row.pk}/",
    ),
    actions__new=Action(
        display_name="New purchase order", attrs__href="/purchasing/orders/new/"
    ),
    page_size=50,
)

purchase_order_create = Form.create(
    auto__model=PurchaseOrder,
    auto__include=["reseller", "note"],
    extra__redirect_to="/purchasing/orders/",
)


class PurchaseOrderDetailPage(Page):
    class Meta:
        title = (
            lambda purchase_order,
            **_: f"PO #{purchase_order.pk} — {purchase_order.reseller}"
        )

    info = html.p(
        children__text=lambda purchase_order,
        **_: f"Reseller: {purchase_order.reseller} · Status: {purchase_order.get_status_display()}",
    )

    lines = Table(
        auto__model=PurchaseOrderLine,
        auto__include=["record", "quantity", "unit_cost"],
        rows=lambda purchase_order, **_: purchase_order.lines.select_related("record"),
        columns__line_total=Column.number(
            attr=None,
            cell__value=lambda row, **_: row.quantity * row.unit_cost,
            cell__format=money,
        ),
        empty_message="No lines yet — add one below.",
    )

    add_header = html.h2("Add a line", attrs__class={"section_title": True})
    add_line = Form.create(
        auto__model=PurchaseOrderLine,
        fields__purchase_order__initial=lambda purchase_order, **_: purchase_order,
        extra__redirect_to=lambda purchase_order,
        **_: f"/purchasing/orders/{purchase_order.pk}/",
    )


rental_agreements = Table(
    auto__model=RentalAgreement,
    auto__include=[
        "pk",
        "customer",
        "status",
        "payment_method",
        "start_date",
        "expected_return_date",
        "returned_date",
    ],
    rows=lambda **_: RentalAgreement.objects.select_related(
        "customer"
    ).prefetch_related("lines"),
    columns__pk__display_name="Rental",
    columns__status__filter__include=True,
    columns__customer__filter__include=True,
    columns__overdue=Column(
        attr=None,
        display_name="Overdue",
        cell__value=lambda row, **_: "Yes" if row.is_overdue else "",
    ),
    columns__total=Column.number(
        attr=None, cell__value=lambda row, **_: row.total, cell__format=money
    ),
    page_size=50,
)

rental_gear = Table(
    auto__model=RentalItem,
    auto__include=[
        "name",
        "category",
        "serial_number",
        "daily_rate",
        "deposit",
        "status",
    ],
    columns__category__filter__include=True,
    columns__status__filter__include=True,
    columns__daily_rate__cell__format=money,
    columns__deposit__cell__format=money,
    columns__edit=Column.edit(
        cell__url=lambda row, **_: f"/rentals/gear/{row.pk}/edit/"
    ),
    actions__new=Action(display_name="New gear", attrs__href="/rentals/gear/new/"),
    page_size=50,
)

rental_item_create = Form.create(
    auto__model=RentalItem,
    extra__redirect_to="/rentals/gear/",
)

rental_item_edit = Form.edit(
    auto__model=RentalItem,
    instance=lambda rental_item, **_: rental_item,
    extra__redirect_to="/rentals/gear/",
)
