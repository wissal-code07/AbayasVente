from django.contrib import admin

from .models import Category, Color, Favorite, Product, ProductImage, ProductVariant, Review, Size


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


class VariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display   = ['name', 'category', 'price', 'old_price', 'stock', 'sold', 'badge', 'is_active', 'created_at']
    list_filter    = ['category', 'badge', 'is_active', 'created_at']
    search_fields  = ['name', 'description']
    prepopulated_fields = {'slug': ('name',)}
    filter_horizontal   = ['sizes', 'colors']
    inlines        = [VariantInline, ProductImageInline]
    list_editable  = ['price', 'is_active']
    readonly_fields = ['sold']

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        form.instance.sync_stock()


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display        = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Color)
class ColorAdmin(admin.ModelAdmin):
    list_display = ['name', 'hex']


@admin.register(Size)
class SizeAdmin(admin.ModelAdmin):
    list_display  = ['name', 'order']
    list_editable = ['order']


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['product', 'user', 'rating', 'verified_purchase', 'is_visible', 'created_at']
    list_filter = ['rating', 'is_visible', 'verified_purchase']
    list_editable = ['is_visible']


admin.site.register(Favorite)
admin.site.site_header = "Abayas Vente — Administration"
