from django.contrib import admin
from .models import ShopSettings, OrderActivityLog, Notification


@admin.register(ShopSettings)
class ShopSettingsAdmin(admin.ModelAdmin):
    list_display = ('shop_name', 'owner_name', 'shop_phone', 'city', 'enable_auto_print', 'updated_at')

    def has_add_permission(self, request):
        return not ShopSettings.objects.exists()


@admin.register(OrderActivityLog)
class OrderActivityLogAdmin(admin.ModelAdmin):
    list_display = ('order', 'action', 'user', 'created_at', 'ip_address')
    list_filter = ('action', 'created_at')
    search_fields = ('order__order_id', 'action', 'details')


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'is_read', 'created_at')
    list_filter = ('is_read', 'created_at')
