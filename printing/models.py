import uuid
from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from customers.models import Customer


class PaperSize(models.Model):
    name = models.CharField(max_length=20, unique=True)
    description = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)

    class Meta:
        ordering = ['sort_order', 'name']

    def __str__(self):
        return self.name


class ColorMode(models.TextChoices):
    BW = 'BW', 'Black & White'
    COLOUR = 'COLOUR', 'Colour'


class PrintSide(models.TextChoices):
    SINGLE = 'SINGLE', 'Single-Sided'
    DOUBLE = 'DOUBLE', 'Double-Sided'


class PrintPricing(models.Model):
    paper_size = models.ForeignKey(PaperSize, on_delete=models.CASCADE, related_name='pricings')
    color_mode = models.CharField(max_length=10, choices=ColorMode.choices)
    print_side = models.CharField(max_length=10, choices=PrintSide.choices)
    price_per_side = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        help_text='Price per printed side in INR (₹)'
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ('paper_size', 'color_mode', 'print_side')
        verbose_name = 'Print Pricing'
        verbose_name_plural = 'Print Pricings'

    def __str__(self):
        return f"{self.paper_size.name} - {self.get_color_mode_display()} - {self.get_print_side_display()}: ₹{self.price_per_side}"


class AdditionalServicePricing(models.Model):
    SERVICE_TYPES = [
        ('BINDING_SPIRAL', 'Spiral Binding'),
        ('BINDING_STAPLE', 'Corner Stapling'),
        ('LAMINATION', 'Lamination (per document/sheet)'),
        ('URGENT_SURCHARGE', 'Urgent Printing Surcharge'),
        ('PAPER_100_GSM', 'Premium Paper Surcharge (100 GSM)'),
    ]
    service_code = models.CharField(max_length=30, choices=SERVICE_TYPES, unique=True)
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=6, decimal_places=2)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name}: ₹{self.price}"

    @classmethod
    def get_price(cls, service_code, default_price=0.00):
        try:
            item = cls.objects.filter(service_code=service_code, is_active=True).first()
            return item.price if item else Decimal(str(default_price))
        except Exception:
            return Decimal(str(default_price))


class Printer(models.Model):
    CONNECTION_CHOICES = [
        ('SPOOLER', 'Windows Spooler (Local / USB)'),
        ('NETWORK', 'Network / IP Printer'),
        ('CUPS', 'CUPS Printer (Linux / Mac)'),
        ('MOCK', 'Virtual / Demo Printer'),
    ]

    STATUS_CHOICES = [
        ('ONLINE', 'Online / Ready'),
        ('PRINTING', 'Printing / Busy'),
        ('OFFLINE', 'Offline'),
        ('ERROR', 'Error / Attention Needed'),
    ]

    name = models.CharField(max_length=100, default='HP LaserJet Pro')
    model_name = models.CharField(max_length=100, blank=True, default='HP LaserJet Pro M404dn')
    connection_type = models.CharField(max_length=20, choices=CONNECTION_CHOICES, default='SPOOLER')
    spooler_name = models.CharField(
        max_length=150,
        blank=True,
        help_text='Exact name of printer in Windows Spooler (e.g. HP LaserJet Pro M404dn)'
    )
    ip_address = models.CharField(max_length=45, blank=True)
    supported_sizes = models.ManyToManyField(PaperSize, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ONLINE')
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    last_heartbeat = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_default', 'name']

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"


class OrderStatus(models.TextChoices):
    PENDING_PAYMENT = 'PENDING_PAYMENT', 'Pending Payment'
    PAID = 'PAID', 'Paid / Pending Queue'
    QUEUED = 'QUEUED', 'In Print Queue'
    PRINTING = 'PRINTING', 'Printing'
    READY = 'READY', 'Ready for Collection'
    DELIVERED = 'DELIVERED', 'Delivered'
    CANCELLED = 'CANCELLED', 'Cancelled'


class PaymentStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    PAID = 'PAID', 'Paid'
    FAILED = 'FAILED', 'Failed'
    REFUNDED = 'REFUNDED', 'Refunded'


class PrintOrder(models.Model):
    order_id = models.CharField(max_length=32, unique=True, db_index=True)
    order_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)

    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True, related_name='orders')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='print_orders')

    status = models.CharField(
        max_length=25,
        choices=OrderStatus.choices,
        default=OrderStatus.PENDING_PAYMENT,
        db_index=True
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING,
        db_index=True
    )

    paper_size = models.ForeignKey(PaperSize, on_delete=models.PROTECT, related_name='orders')
    color_mode = models.CharField(max_length=10, choices=ColorMode.choices, default=ColorMode.BW)
    print_side = models.CharField(max_length=10, choices=PrintSide.choices, default=PrintSide.SINGLE)
    orientation = models.CharField(
        max_length=15,
        choices=[('PORTRAIT', 'Portrait'), ('LANDSCAPE', 'Landscape')],
        default='PORTRAIT'
    )
    copies = models.PositiveIntegerField(default=1)

    page_range_type = models.CharField(
        max_length=15,
        choices=[('ALL', 'All Pages'), ('CUSTOM', 'Custom Pages')],
        default='ALL'
    )
    custom_page_range = models.CharField(max_length=100, blank=True, help_text='e.g. 1-5, 8, 11-14')

    paper_quality = models.CharField(
        max_length=20,
        choices=[('75_GSM', 'Standard (75 GSM)'), ('100_GSM', 'Premium Bond (100 GSM)')],
        default='75_GSM'
    )
    binding = models.CharField(
        max_length=20,
        choices=[('NONE', 'No Binding'), ('SPIRAL', 'Spiral Binding'), ('STAPLE', 'Corner Staple')],
        default='NONE'
    )
    lamination = models.BooleanField(default=False)
    is_urgent = models.BooleanField(default=False)
    special_instructions = models.TextField(blank=True)

    # Page counting metrics
    base_pages_count = models.PositiveIntegerField(default=1)
    total_sides_printed = models.PositiveIntegerField(default=1)
    sheets_used = models.PositiveIntegerField(default=1)

    # Financial breakdown
    rate_per_side = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    binding_cost = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    lamination_cost = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    urgent_cost = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    paper_quality_cost = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    tax_amount = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    discount_amount = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    # Operational tracking
    assigned_printer = models.ForeignKey(Printer, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_orders')
    assigned_staff = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='staff_assigned_orders')

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    printed_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.order_id} - {self.customer.full_name if self.customer else 'Guest'} (₹{self.total_price})"

    @classmethod
    def generate_order_id(cls):
        from django.utils import timezone
        import random
        date_str = timezone.now().strftime('%Y%m%d')
        random_suffix = ''.join(random.choices('ABCDEFGHJKLMNPQRSTUVWXYZ23456789', k=4))
        candidate = f"SXC-{date_str}-{random_suffix}"
        while cls.objects.filter(order_id=candidate).exists():
            random_suffix = ''.join(random.choices('ABCDEFGHJKLMNPQRSTUVWXYZ23456789', k=4))
            candidate = f"SXC-{date_str}-{random_suffix}"
        return candidate


class PrintOrderFile(models.Model):
    order = models.ForeignKey(PrintOrder, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='print_documents/%Y/%m/%d/')
    original_name = models.CharField(max_length=255)
    file_type = models.CharField(max_length=20)
    file_size = models.PositiveIntegerField(help_text='File size in bytes')
    detected_pages = models.PositiveIntegerField(default=1)
    page_thumbnail = models.ImageField(upload_to='thumbnails/%Y/%m/%d/', blank=True, null=True)
    is_purged = models.BooleanField(default=False, help_text='True if file was deleted for customer privacy')
    purged_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.original_name} ({self.detected_pages} pages)"


class PrintJob(models.Model):
    JOB_STATUS = [
        ('QUEUED', 'Queued'),
        ('SENDING', 'Sending to Printer'),
        ('PRINTING', 'Printing'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
    ]

    order = models.ForeignKey(PrintOrder, on_delete=models.CASCADE, related_name='jobs')
    printer = models.ForeignKey(Printer, on_delete=models.PROTECT, related_name='jobs')
    status = models.CharField(max_length=20, choices=JOB_STATUS, default='QUEUED', db_index=True)
    priority = models.PositiveIntegerField(default=10, help_text='Lower number = higher priority')
    retry_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    job_identifier = models.CharField(max_length=100, blank=True, help_text='Spooler job ID')
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['priority', 'created_at']

    def __str__(self):
        return f"Job #{self.id} for Order {self.order.order_id} on {self.printer.name}"
