from django.db import models
from django.contrib.auth.models import User
from django.db.models import Sum


class Customer(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='customer_account'
    )
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=15, db_index=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    is_registered = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Customer'
        verbose_name_plural = 'Customers'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.full_name} ({self.phone})"

    @property
    def total_orders(self):
        return self.orders.count()

    @property
    def total_spending(self):
        total = self.orders.filter(payment_status='PAID').aggregate(
            total=Sum('total_price')
        )['total']
        return total or 0.00
