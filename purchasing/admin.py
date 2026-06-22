from django.contrib import admin

from .models import PurchaseOrder, PurchaseOrderLine, Reseller, ResellerProduct

admin.site.register(Reseller)
admin.site.register(ResellerProduct)
admin.site.register(PurchaseOrder)
admin.site.register(PurchaseOrderLine)
