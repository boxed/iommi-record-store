from django.db import models
from django.db.models import F


class Artist(models.Model):
    name = models.CharField(max_length=255, unique=True)
    country = models.CharField(max_length=128, blank=True)

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name


class Genre(models.Model):
    name = models.CharField(max_length=128, unique=True)

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name


class Label(models.Model):
    name = models.CharField(max_length=255, unique=True)

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name


class RecordQuerySet(models.QuerySet):
    def in_stock(self):
        return self.filter(stock_quantity__gt=0)

    def needs_reorder(self):
        return self.filter(is_active=True, stock_quantity__lte=F('reorder_threshold'))


class Record(models.Model):
    """A title we sell. Stock is tracked directly on the record."""

    FORMAT_LP = 'lp'
    FORMAT_7 = '7inch'
    FORMAT_CD = 'cd'
    FORMAT_CASSETTE = 'cassette'
    FORMAT_CHOICES = [
        (FORMAT_LP, 'LP (12")'),
        (FORMAT_7, '7" single'),
        (FORMAT_CD, 'CD'),
        (FORMAT_CASSETTE, 'Cassette'),
    ]

    title = models.CharField(max_length=255)
    artist = models.ForeignKey(Artist, on_delete=models.PROTECT, related_name='records')
    genre = models.ForeignKey(Genre, null=True, blank=True, on_delete=models.SET_NULL, related_name='records')
    label = models.ForeignKey(Label, null=True, blank=True, on_delete=models.SET_NULL, related_name='records')

    record_format = models.CharField(max_length=20, choices=FORMAT_CHOICES, default=FORMAT_LP)
    release_year = models.IntegerField(null=True, blank=True)
    barcode = models.CharField(max_length=64, blank=True)
    description = models.TextField(blank=True)

    price = models.DecimalField(max_digits=8, decimal_places=2, help_text='Retail price')
    cost = models.DecimalField(max_digits=8, decimal_places=2, default=0, help_text='Our last purchase cost')

    stock_quantity = models.IntegerField(default=0)
    reorder_threshold = models.IntegerField(default=3, help_text='Reorder when stock drops to or below this')
    is_active = models.BooleanField(default=True)

    created = models.DateTimeField(auto_now_add=True)

    objects = RecordQuerySet.as_manager()

    class Meta:
        ordering = ('artist__name', 'title')

    def __str__(self):
        return f'{self.artist} – {self.title}'

    @property
    def in_stock(self):
        return self.stock_quantity > 0

    @property
    def needs_reorder(self):
        return self.is_active and self.stock_quantity <= self.reorder_threshold
