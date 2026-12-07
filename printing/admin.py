from django.contrib import admin
from .models import (
    PaperSize, PrintPricing, AdditionalServicePricing,
    Printer, PrintOrder, PrintOrderFile, PrintJob
)


class PrintOrderFileInline(admin.TabularInline):
    model = PrintOrderFile
    extra = 0
    readonly_fields = ('file_size', 'detected_pages')


class PrintJobInline(admin.TabularInline):
    model = PrintJob
    extra = 0


@admin.register(PaperSize)
class PaperSizeAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'sort_order', 'is_active')
    list_editable = ('sort_order', 'is_active')


@admin.register(PrintPricing)
class PrintPricingAdmin(admin.ModelAdmin):
    list_display = ('paper_size', 'color_mode', 'print_side', 'price_per_side', 'is_active')
    list_filter = ('paper_size', 'color_mode', 'print_side', 'is_active')
    list_editable = ('price_per_side', 'is_active')


@admin.register(AdditionalServicePricing)
class AdditionalServicePricingAdmin(admin.ModelAdmin):
    list_display = ('name', 'service_code', 'price', 'is_active')
    list_editable = ('price', 'is_active')


@admin.register(Printer)
class PrinterAdmin(admin.ModelAdmin):
    list_display = ('name', 'model_name', 'connection_type', 'status', 'is_default', 'is_active')
    list_filter = ('connection_type', 'status', 'is_default', 'is_active')
    list_editable = ('status', 'is_default', 'is_active')


@admin.register(PrintOrder)
class PrintOrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_id', 'customer', 'paper_size', 'color_mode', 'print_side',
        'copies', 'total_price', 'status', 'payment_status', 'created_at'
    )
    list_filter = ('status', 'payment_status', 'color_mode', 'print_side', 'paper_size', 'created_at')
    search_fields = ('order_id', 'customer__full_name', 'customer__phone')
    inlines = [PrintOrderFileInline, PrintJobInline]


@admin.register(PrintJob)
class PrintJobAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'printer', 'status', 'priority', 'retry_count', 'created_at')
    list_filter = ('status', 'printer', 'created_at')
