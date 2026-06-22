"""Storefront (store.localhost). Public site with the shop, cart and customer portal."""

from django.contrib import admin

from core.auth import LoginCodeForm, LoginRequestForm, logout_view
from record_store.iommi import path
from store import views

urlpatterns = [
    path('', views.home),
    path('store/', views.StorePage),
    path('store/<int:pk>/add/', views.add_to_cart),
    path('store/<int:pk>/', views.record_detail),

    path('cart/', views.cart_view),
    path('cart/remove/<int:line_pk>/', views.remove_from_cart),

    path('register/', views.register_form),
    path('account/', views.AccountPage),
    path('rentals/', views.RentalsPage),

    path('login/', LoginRequestForm, name='login'),
    path('login/code/', LoginCodeForm),
    path('logout/', logout_view),

    path('admin/', admin.site.urls),
]
