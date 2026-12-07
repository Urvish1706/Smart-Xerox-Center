from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.contrib import messages

from printing.models import PrintOrder, OrderStatus, PaymentStatus
from dashboard.services.invoice_service import InvoiceGenerator
from dashboard.models import ShopSettings


@login_required
def customer_dashboard(request):
    """
    Personal dashboard for registered customers: active orders, history, spending stats.
    """
    customer_account = getattr(request.user, 'customer_account', None)
    if customer_account:
        orders = PrintOrder.objects.filter(customer=customer_account).prefetch_related('files').order_by('-created_at')
    else:
        orders = PrintOrder.objects.filter(user=request.user).prefetch_related('files').order_by('-created_at')

    active_orders = orders.filter(status__in=[
        OrderStatus.PENDING_PAYMENT,
        OrderStatus.PAID,
        OrderStatus.QUEUED,
        OrderStatus.PRINTING,
        OrderStatus.READY
    ])
    completed_orders = orders.filter(status=OrderStatus.DELIVERED)

    total_orders_count = orders.count()
    total_spent = sum(o.total_price for o in orders if o.payment_status == PaymentStatus.PAID)

    context = {
        'orders': orders,
        'active_orders': active_orders,
        'completed_orders': completed_orders,
        'total_orders_count': total_orders_count,
        'total_spent': total_spent,
    }
    return render(request, 'customers/dashboard.html', context)


def track_order(request, order_token):
    """
    Public live order tracking timeline accessible via secure order token.
    Shows the step-by-step progress from Pending Payment to Delivered.
    """
    order = get_object_or_404(PrintOrder.objects.prefetch_related('files', 'activity_logs', 'payments'), order_token=order_token)
    shop_settings = ShopSettings.get_settings()

    # Step status map for progress timeline
    steps = [
        {'id': 'PAYMENT', 'name': 'Order Placed & Payment', 'icon': 'bi-credit-card'},
        {'id': 'QUEUED', 'name': 'Added to Print Queue', 'icon': 'bi-clock-history'},
        {'id': 'PRINTING', 'name': 'Printing Document', 'icon': 'bi-printer'},
        {'id': 'READY', 'name': 'Ready for Collection', 'icon': 'bi-check-circle'},
        {'id': 'DELIVERED', 'name': 'Collected / Delivered', 'icon': 'bi-bag-check-fill'},
    ]

    # Map current status to step index (0 to 4)
    status_order_map = {
        OrderStatus.PENDING_PAYMENT: 0,
        OrderStatus.PAID: 1,
        OrderStatus.QUEUED: 1,
        OrderStatus.PRINTING: 2,
        OrderStatus.READY: 3,
        OrderStatus.DELIVERED: 4,
        OrderStatus.CANCELLED: -1,
    }
    current_step = status_order_map.get(order.status, 0)

    context = {
        'order': order,
        'shop_settings': shop_settings,
        'steps': steps,
        'current_step': current_step,
    }
    return render(request, 'customers/track_order.html', context)


def api_order_status(request, order_token):
    """
    Lightweight endpoint for frontend auto-polling status changes.
    """
    order = get_object_or_404(PrintOrder, order_token=order_token)
    status_order_map = {
        OrderStatus.PENDING_PAYMENT: 0,
        OrderStatus.PAID: 1,
        OrderStatus.QUEUED: 1,
        OrderStatus.PRINTING: 2,
        OrderStatus.READY: 3,
        OrderStatus.DELIVERED: 4,
        OrderStatus.CANCELLED: -1,
    }
    return JsonResponse({
        'status': order.status,
        'status_display': order.get_status_display(),
        'payment_status': order.payment_status,
        'payment_status_display': order.get_payment_status_display(),
        'current_step': status_order_map.get(order.status, 0),
        'is_ready': order.status == OrderStatus.READY,
        'is_delivered': order.status == OrderStatus.DELIVERED,
    })


def download_invoice(request, order_token):
    """
    Generates and returns professional PDF invoice download.
    """
    order = get_object_or_404(PrintOrder, order_token=order_token)
    pdf_bytes = InvoiceGenerator.generate_invoice_pdf(order)

    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="SmartXerox_Invoice_{order.order_id}.pdf"'
    return response
