import django_filters

from .models import Product


class ProductFilter(django_filters.FilterSet):
    min_price = django_filters.NumberFilter(field_name='price', lookup_expr='gte')
    max_price = django_filters.NumberFilter(field_name='price', lookup_expr='lte')
    category  = django_filters.CharFilter(field_name='category__slug')
    color     = django_filters.CharFilter(field_name='colors__name', lookup_expr='iexact')
    size      = django_filters.CharFilter(field_name='sizes__name',  lookup_expr='iexact')
    badge     = django_filters.CharFilter(field_name='badge', lookup_expr='exact')
    promo     = django_filters.BooleanFilter(method='filtrer_promo')
    in_stock  = django_filters.BooleanFilter(method='filtrer_stock')

    class Meta:
        model  = Product
        fields = ['category', 'color', 'size', 'badge', 'min_price', 'max_price']

    def filtrer_promo(self, queryset, name, value):
        from django.db.models import F, Q
        condition = Q(badge='promo') | Q(old_price__gt=F('price'))
        return queryset.filter(condition) if value else queryset.exclude(condition)

    def filtrer_stock(self, queryset, name, value):
        return queryset.filter(stock__gt=0) if value else queryset.filter(stock=0)
