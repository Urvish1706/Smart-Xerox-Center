import uuid
from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from printing.models import PrintOrder


class ShopSettings(models.Model):
    shop_name = models.CharField(max_length=100, default='Smart Xerox Center')
    owner_name = models.CharField(max_length=100, default='Urvish Patel')
    shop_phone = models.CharField(max_length=20, default='+91 90815 01613')
    shop_email = models.EmailField(default='urvish@smartxerox.in')
    address_line = models.CharField(max_length=255, default='Shop No. 12, Sahjanand Complex, C.G. Road')
    city = models.CharField(max_length=50, default='Ahmedabad')
    state = models.CharField(max_length=50, default='Gujarat')
    pincode = models.CharField(max_length=10, default='380009')
    gst_number = models.CharField(max_length=20, blank=True, default='24AABCS1429B1Z')

    # Payment settings
    upi_id = models.CharField(max_length=100, default='urvishpatel008@okaxis')
    upi_name = models.CharField(max_length=100, default='Smart Xerox Center')
    razorpay_key_id = models.CharField(max_length=100, default='rzp_test_demo_key_smart_xerox')
    razorpay_key_secret = models.CharField(max_length=100, default='demo_secret_smart_xerox_2026')

    # Operational settings
    public_shop_url = models.CharField(
        max_length=255,
        default='http://127.0.0.1:8000',
        help_text='Configured public URL used when generating the Shop QR Code'
    )
    tax_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text='GST / Tax % added to print jobs (e.g. 5.00 or 18.00)'
    )
    enable_auto_print = models.BooleanField(
        default=False,
        help_text='Require explicit admin toggle before auto-sending to print queue'
    )
    business_hours = models.CharField(max_length=100, default='9:00 AM - 9:00 PM (Monday - Saturday)')

    # Privacy & Document Retention
    file_retention_days = models.PositiveIntegerField(
        default=2,
        help_text='Number of days after delivery/cancellation before customer files are auto-purged'
    )
    enable_auto_cleanup = models.BooleanField(
        default=True,
        help_text='Automatically purge customer files after retention window'
    )

    # Branding & QR
    logo = models.ImageField(upload_to='shop_branding/', blank=True, null=True)
    qr_code_image = models.ImageField(upload_to='shop_qr/', blank=True, null=True)

    # Standalone print agent auth token
    print_agent_api_token = models.CharField(
        max_length=64,
        default='sxc_agent_secret_token_urvish_patel_2026'
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Shop Settings'
        verbose_name_plural = 'Shop Settings'

    def __str__(self):
        return f"{self.shop_name} - {self.owner_name} ({self.city})"

    @classmethod
    def get_settings(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj


class OrderActivityLog(models.Model):
    order = models.ForeignKey(PrintOrder, on_delete=models.CASCADE, related_name='activity_logs')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=100)
    details = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.order.order_id} - {self.action} at {self.created_at.strftime('%d-%m-%Y %H:%M')}"


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='notifications')
    title = models.CharField(max_length=150)
    message = models.TextField()
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title
