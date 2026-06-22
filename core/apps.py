from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = 'core'

    def ready(self):
        from iommi.style import register_style

        from record_store.style import record_store

        register_style('record_store', record_store)

        # These models filter/search on a non-unique `name`; opt in explicitly.
        from iommi import register_search_fields

        from core.models import Customer
        from rentals.models import RentalItem

        register_search_fields(model=Customer, search_fields=['name'], allow_non_unique=True)
        register_search_fields(model=RentalItem, search_fields=['name'], allow_non_unique=True)

        # Path decoding: a `<record_pk>` URL component is turned into a `record`
        # object (etc.) and made available as an evaluate parameter to iommi views.
        from iommi.path import register_path_decoding

        from catalog.models import Record
        from purchasing.models import PurchaseOrder

        register_path_decoding(
            record_pk=Record,
            customer_pk=Customer,
            purchase_order_pk=PurchaseOrder,
            rental_item_pk=RentalItem,
        )
