from django.contrib import admin

from .models import RentalAgreement, RentalItem, RentalLine

admin.site.register(RentalItem)
admin.site.register(RentalAgreement)
admin.site.register(RentalLine)
