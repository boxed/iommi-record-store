"""
Internal site navigation (iommi MainMenu).

Each ``M`` whose ``view`` is set generates its own URL pattern via
``menu.urlpatterns()`` (wired up in urls_internal.py). The item key becomes the
URL segment, so ``inventory=M(view=views.inventory)`` serves ``/inventory/``. Most
views are bare iommi Tables mounted directly (no Page wrapper needed).
"""

from iommi.main_menu import M, MainMenu

from internal import views

menu = MainMenu(
    items=dict(
        # Root dashboard. path='' + url='/' makes this the internal landing page.
        dashboard=M(
            view=views.DashboardPage,
            icon='gauge',
            path='',
            url='/',
            display_name='Dashboard',
        ),
        inventory=M(
            view=views.inventory,
            icon='compact-disc',
        ),
        sales=M(
            view=views.sales,
            icon='receipt',
        ),
        customers=M(
            view=views.customers,
            icon='users',
        ),
        purchasing=M(
            view=views.ReorderPage,
            icon='truck',
            display_name='Purchasing',
            items=dict(
                resellers=M(view=views.ResellerInventoryPage, icon='warehouse', display_name='Reseller catalogues'),
                orders=M(view=views.purchase_orders, icon='file-invoice', display_name='Purchase orders'),
            ),
        ),
        rentals=M(
            view=views.rental_agreements,
            icon='guitar',
            display_name='Rentals',
            items=dict(
                gear=M(view=views.rental_gear, icon='sliders', display_name='Gear'),
            ),
        ),
    )
)
