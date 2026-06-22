from django.contrib import admin

from .models import Artist, Genre, Label, Record

admin.site.register(Artist)
admin.site.register(Genre)
admin.site.register(Label)
admin.site.register(Record)
