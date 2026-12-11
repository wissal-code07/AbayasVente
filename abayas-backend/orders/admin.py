from django.contrib import admin

from .models import Coupon, Order, OrderItem, OrderStatusHistory, Wilaya


class OrderItemInline(admin.TabularInline):
    model           = OrderItem
    extra           = 0
    readonly_fields = ['product', 'variant', 'product_name', 'product_price', 'quantity', 'size', 'color']
    can_delete      = False


class HistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0
    readonly_fields = ['status', 'note', 'changed_by', 'created_at']
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display    = ['order_number', 'user', 'status', 'payment_status', 'delivery_method',
                       'payment_method', 'total', 'created_at']
    list_filter     = ['status', 'payment_status', 'delivery_method', 'payment_method', 'created_at']
    search_fields   = ['order_number', 'user__email', 'shipping_name', 'shipping_phone']
    readonly_fields = ['order_number', 'status', 'subtotal', 'discount', 'delivery_price', 'total',
                       'created_at', 'updated_at']
    inlines         = [OrderItemInline, HistoryInline]
    ordering        = ['-created_at']


@admin.register(Wilaya)
class WilayaAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'standard_price', 'express_price', 'relay_price', 'delay_days', 'is_active']
    list_editable = ['standard_price', 'express_price', 'relay_price', 'delay_days', 'is_active']
    search_fields = ['name']


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ['code', 'type', 'value', 'min_amount', 'used_count', 'max_uses', 'valid_to', 'is_active']
    list_filter = ['is_active', 'type']
    search_fields = ['code']
