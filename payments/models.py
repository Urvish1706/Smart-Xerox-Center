from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from printing.models import PrintOrder, OrderStatus, PaymentStatus


class PaymentMethod(models.TextChoices):
    RAZORPAY = 'RAZORPAY', 'Razorpay Online (UPI/Cards/Netbanking)'
    UPI_MANUAL = 'UPI_MANUAL', 'Shop UPI QR (Manual Verification)'
    CASH = 'CASH', 'Cash at Shop Counter'


class Payment(models.Model):
    order = models.ForeignKey(PrintOrder, on_delete=models.CASCADE, related_name='payments')
    transaction_id = models.CharField(max_length=64, unique=True, db_index=True)
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices, default=PaymentMethod.RAZORPAY)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING,
        db_index=True
    )

    # Razorpay specific fields
    razorpay_order_id = models.CharField(max_length=100, blank=True)
    razorpay_payment_id = models.CharField(max_length=100, blank=True)
    razorpay_signature = models.CharField(max_length=255, blank=True)

    # Manual UPI reference (UTR / Transaction ID entered by customer)
    upi_reference_number = models.CharField(max_length=100, blank=True)

    # Shop verification audit
    verified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_payments')
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Payment {self.transaction_id} for Order {self.order.order_id}: ₹{self.amount} ({self.get_status_display()})"

    def mark_as_verified(self, admin_user=None, notes=''):
        from django.utils import timezone
        self.status = PaymentStatus.PAID
        self.verified_at = timezone.now()
        if admin_user:
            self.verified_by = admin_user
        if notes:
            self.notes = f"{self.notes}\n{notes}".strip()
        self.save()

        # Update associated order
        self.order.payment_status = PaymentStatus.PAID
        if self.order.status == OrderStatus.PENDING_PAYMENT:
            # Check if auto print is enabled or move to QUEUED
            try:
                from dashboard.models import ShopSettings
                settings = ShopSettings.get_settings()
                if settings.enable_auto_print and self.order.assigned_printer:
                    self.order.status = OrderStatus.QUEUED
                else:
                    self.order.status = OrderStatus.PAID
            except Exception:
                self.order.status = OrderStatus.PAID
        self.order.save()

        # Activity log
        try:
            from dashboard.models import OrderActivityLog
            OrderActivityLog.objects.create(
                order=self.order,
                user=admin_user,
                action='Payment Verified',
                details=f"Payment of ₹{self.amount} verified via {self.get_payment_method_display()} (Txn: {self.transaction_id})"
            )
        except Exception:
            pass
