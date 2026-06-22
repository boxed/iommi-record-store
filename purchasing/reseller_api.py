"""
Fake reseller API client.

In a real system this would make HTTP calls to each wholesaler. Here it
deterministically fabricates a catalogue per reseller (seeded from the reseller
slug and our own records) so the back-order workflow is fully demoable offline.
"""

import hashlib
from dataclasses import dataclass
from decimal import Decimal


@dataclass
class ResellerCatalogueItem:
    barcode: str
    title: str
    artist_name: str
    record_format: str
    wholesale_price: Decimal
    available_quantity: int


def _seed(*parts):
    """Deterministic pseudo-random int from the given parts."""
    h = hashlib.sha256('|'.join(str(p) for p in parts).encode()).hexdigest()
    return int(h[:8], 16)


def fetch_catalogue(reseller):
    """Pretend to call ``reseller``'s API and return what they have in stock.

    Each reseller stocks a deterministic subset of our records (so links resolve)
    plus their own wholesale price and availability.
    """
    from catalog.models import Record

    items = []
    for record in Record.objects.select_related('artist').filter(is_active=True):
        s = _seed(reseller.api_slug, record.barcode or record.pk)
        # Roughly 70% of the catalogue is carried by any given reseller.
        if s % 10 < 3:
            continue
        available = s % 40 + 1
        # Wholesale price hovers a bit below our cost basis.
        factor = Decimal('0.55') + (Decimal(s % 25) / Decimal('100'))
        wholesale = (record.price * factor).quantize(Decimal('0.01'))
        items.append(
            ResellerCatalogueItem(
                barcode=record.barcode,
                title=record.title,
                artist_name=record.artist.name,
                record_format=record.record_format,
                wholesale_price=wholesale,
                available_quantity=available,
            )
        )
    return items
