from django.contrib import admin
from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('transaction_id', 'order', 'payment_method', 'amount', 'status', 'created_at', 'verified_by')
    list_filter = ('payment_method', 'status', 'created_at')
    search_fields = ('transaction_id', 'order__order_id', 'upi_reference_number', 'razorpay_payment_id')
