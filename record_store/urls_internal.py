"""Back-office (internal.localhost). Gated behind staff login by middleware.

Most pages come from the MainMenu via ``menu.urlpatterns()``. CRUD endpoints that
aren't menu items (create/edit forms, PO detail) are declared explicitly *before*
the menu patterns so they take precedence.
"""

from django.contrib import admin

from core.auth import StaffLoginForm, logout_view
from internal import views
from record_store.iommi import path
from record_store.menu import menu

urlpatterns = [
    path('login/', StaffLoginForm, name='login'),
    path('logout/', logout_view),
    path('admin/', admin.site.urls),

    # CRUD endpoints. The <model_pk> components are decoded into model instances
    # (see core.apps.CoreConfig.ready) and reach the iommi views as evaluate params.
    path('inventory/new/', views.record_create),
    path('inventory/<record_pk>/edit/', views.record_edit),

    path('customers/<customer_pk>/edit/', views.customer_edit),

    path('purchasing/orders/new/', views.purchase_order_create),
    path('purchasing/orders/<purchase_order_pk>/', views.PurchaseOrderDetailPage),

    path('rentals/gear/new/', views.rental_item_create),
    path('rentals/gear/<rental_item_pk>/edit/', views.rental_item_edit),
] + menu.urlpatterns()
