"""Back-office purchasing logic: reseller sync and reorder recommendations."""

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.db.models import F, Sum
from django.utils import timezone

from catalog.models import Record

from .models import Reseller, ResellerProduct
from .reseller_api import fetch_catalogue


def sync_reseller_inventory(reseller):
    """Pull the reseller's catalogue (fake API) into ResellerProduct rows.

    Returns the number of products upserted. Matches to our Records by barcode.
    """
    record_by_barcode = {r.barcode: r for r in Record.objects.exclude(barcode='') if r.barcode}
    count = 0
    for item in fetch_catalogue(reseller):
        ResellerProduct.objects.update_or_create(
            reseller=reseller,
            barcode=item.barcode,
            defaults=dict(
                record=record_by_barcode.get(item.barcode),
                title=item.title,
                artist_name=item.artist_name,
                record_format=item.record_format,
                wholesale_price=item.wholesale_price,
                available_quantity=item.available_quantity,
            ),
        )
        count += 1
    return count


def sync_all_resellers():
    return {reseller.name: sync_reseller_inventory(reseller) for reseller in Reseller.objects.all()}


@dataclass
class Recommendation:
    record: Record
    sold_recently: int
    stock_quantity: int
    reorder_threshold: int
    recommended_quantity: int
    best_offer: ResellerProduct | None

    @property
    def estimated_cost(self):
        if not self.best_offer:
            return None
        return self.recommended_quantity * self.best_offer.wholesale_price


def reorder_recommendations(days=90):
    """Recommend what to back-order, based on recent sales velocity vs stock.

    For every active record at/below its reorder threshold, recommend enough to
    cover the sales seen over ``days`` (a simple velocity heuristic), and pick the
    cheapest reseller that can actually supply it.
    """
    since = timezone.now() - timedelta(days=days)

    sold_by_record = {
        row['record']: row['n']
        for row in (
            Record.objects.filter(
                order_lines__order__placed_at__gte=since,
            )
            .values(record=F('pk'))
            .annotate(n=Sum('order_lines__quantity'))
        )
    }

    recommendations = []
    for record in Record.objects.needs_reorder().select_related('artist'):
        sold = sold_by_record.get(record.pk, 0)
        # Target: cover recent demand and refill to a small buffer above threshold.
        target = max(sold, record.reorder_threshold + 1)
        recommended = max(target - record.stock_quantity, 1)

        best_offer = (
            ResellerProduct.objects.filter(record=record, available_quantity__gt=0)
            .order_by('wholesale_price')
            .first()
        )

        recommendations.append(
            Recommendation(
                record=record,
                sold_recently=sold,
                stock_quantity=record.stock_quantity,
                reorder_threshold=record.reorder_threshold,
                recommended_quantity=recommended,
                best_offer=best_offer,
            )
        )

    # Most urgent first: biggest gap between demand and stock.
    recommendations.sort(key=lambda r: (r.stock_quantity - r.sold_recently))
    return recommendations
