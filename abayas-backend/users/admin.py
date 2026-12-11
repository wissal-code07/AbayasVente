from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import Address, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display   = ['email', 'first_name', 'last_name', 'phone', 'is_active', 'is_staff', 'created_at']
    list_filter    = ['is_active', 'is_staff', 'created_at']
    search_fields  = ['email', 'first_name', 'last_name']
    ordering       = ['-created_at']

    fieldsets = (
        (None,           {'fields': ('email', 'password')}),
        ('Informations', {'fields': ('first_name', 'last_name', 'phone')}),
        ('Permissions',  {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Dates',        {'fields': ('last_login', 'created_at')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'first_name', 'last_name', 'phone', 'password1', 'password2'),
        }),
    )
    readonly_fields = ['created_at', 'last_login']


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display  = ['user', 'label', 'city', 'wilaya', 'is_default']
    list_filter   = ['wilaya', 'is_default']
    search_fields = ['user__email', 'first_name', 'last_name', 'city']
