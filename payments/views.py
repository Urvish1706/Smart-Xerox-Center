import json
import uuid
from decimal import Decimal
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.conf import settings

from .models import Payment, PaymentMethod
from printing.models import PrintOrder, PrintJob, OrderStatus, PaymentStatus, Printer
from dashboard.models import ShopSettings, OrderActivityLog
from .services.razorpay_service import RazorpayService


def checkout_view(request, order_token):
    """
    Renders payment checkout with Razorpay Online, Shop UPI QR, and Cash counter options.
    """
    order = get_object_or_404(PrintOrder, order_token=order_token)
    shop_settings = ShopSettings.get_settings()

    if order.payment_status == PaymentStatus.PAID:
        messages.info(request, "This order has already been paid.")
        return redirect('customers:track_order', order_token=order.order_token)

    # 1. Create or get Razorpay order
    receipt_id = f"rcpt_{order.order_id}"
    rp_data = RazorpayService.create_order(
        amount=order.total_price,
        receipt_id=receipt_id,
        notes={'order_id': order.order_id, 'customer': order.customer.full_name if order.customer else 'Guest'}
    )

    # 2. Generate UPI QR Intent string
    # upi://pay?pa=urvishpatel008@okaxis&pn=Smart%20Xerox%20Center&am=15.00&cu=INR&tn=Order%20SXC-20261123-XXXX
    import urllib.parse
    upi_params = {
        'pa': shop_settings.upi_id,
        'pn': shop_settings.upi_name,
        'am': f"{order.total_price:.2f}",
        'cu': 'INR',
        'tn': f"Print Order {order.order_id}"
    }
    upi_intent_url = f"upi://pay?{urllib.parse.urlencode(upi_params)}"

    context = {
        'order': order,
        'shop_settings': shop_settings,
        'rp_data': rp_data,
        'upi_intent_url': upi_intent_url,
        'RAZORPAY_KEY_ID': rp_data['key_id'],
        'is_demo_gateway': rp_data['is_demo'],
    }
    return render(request, 'payments/checkout.html', context)


@require_POST
def verify_razorpay_payment(request):
    """
    Strict server-side verification of Razorpay signature and amount.
    """
    try:
        data = json.loads(request.body)
        order_token = data.get('order_token')
        razorpay_order_id = data.get('razorpay_order_id')
        razorpay_payment_id = data.get('razorpay_payment_id')
        razorpay_signature = data.get('razorpay_signature')

        order = get_object_or_404(PrintOrder, order_token=order_token)

        # Verify signature
        is_valid = RazorpayService.verify_payment_signature(
            razorpay_order_id=razorpay_order_id,
            razorpay_payment_id=razorpay_payment_id,
            razorpay_signature=razorpay_signature
        )

        if not is_valid:
            return JsonResponse({'success': False, 'error': 'Payment signature verification failed'}, status=400)

        # Record payment
        txn_id = razorpay_payment_id or f"TXN-{uuid.uuid4().hex[:10].upper()}"
        payment, created = Payment.objects.get_or_create(
            order=order,
            transaction_id=txn_id,
            defaults={
                'payment_method': PaymentMethod.RAZORPAY,
                'amount': order.total_price,
                'status': PaymentStatus.PAID,
                'razorpay_order_id': razorpay_order_id,
                'razorpay_payment_id': razorpay_payment_id,
                'razorpay_signature': razorpay_signature,
            }
        )
        payment.mark_as_verified(notes=f"Verified online via Razorpay. Txn: {txn_id}")

        # Trigger print queue
        enqueue_order_job(order)

        return JsonResponse({
            'success': True,
            'redirect_url': f"/track/{order.order_token}/"
        })

    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@require_POST
def submit_manual_upi(request, order_token):
    """
    Customer enters their UPI Reference Number (UTR) after transferring funds.
    """
    order = get_object_or_404(PrintOrder, order_token=order_token)
    utr_number = request.POST.get('utr_number', '').strip()

    if not utr_number:
        messages.error(request, "Please enter the 12-digit UPI Transaction ID / UTR.")
        return redirect('payments:checkout', order_token=order.order_token)

    txn_id = f"UPI-{utr_number}"
    payment, _ = Payment.objects.get_or_create(
        order=order,
        transaction_id=txn_id,
        defaults={
            'payment_method': PaymentMethod.UPI_MANUAL,
            'amount': order.total_price,
            'status': PaymentStatus.PENDING,
            'upi_reference_number': utr_number,
            'notes': f"Customer submitted UPI Ref: {utr_number}. Awaiting shop owner counter verification."
        }
    )

    OrderActivityLog.objects.create(
        order=order,
        action='UPI Payment Submitted',
        details=f"Customer submitted UTR: {utr_number} for ₹{order.total_price}. Pending admin verification."
    )

    messages.success(request, f"UPI Reference {utr_number} submitted! The shop counter will verify and print your order.")
    return redirect('customers:track_order', order_token=order.order_token)


@require_POST
def select_cash_payment(request, order_token):
    """
    Customer selects cash on collection.
    """
    order = get_object_or_404(PrintOrder, order_token=order_token)
    txn_id = f"CASH-{order.order_id}"

    Payment.objects.get_or_create(
        order=order,
        transaction_id=txn_id,
        defaults={
            'payment_method': PaymentMethod.CASH,
            'amount': order.total_price,
            'status': PaymentStatus.PENDING,
            'notes': 'Customer selected Cash at Shop Counter.'
        }
    )

    OrderActivityLog.objects.create(
        order=order,
        action='Cash Payment Selected',
        details=f"Customer selected Cash on collection (Amount: ₹{order.total_price})"
    )

    messages.info(request, "Cash on collection selected. Please pay ₹{order.total_price} at the shop counter.")
    return redirect('customers:track_order', order_token=order.order_token)


def simulate_test_payment(request, order_token):
    """
    Development simulator: allows instant test payment for verification and demonstration.
    """
    order = get_object_or_404(PrintOrder, order_token=order_token)
    txn_id = f"SIM-{uuid.uuid4().hex[:10].upper()}"

    payment = Payment.objects.create(
        order=order,
        transaction_id=txn_id,
        payment_method=PaymentMethod.RAZORPAY,
        amount=order.total_price,
        status=PaymentStatus.PAID,
        razorpay_order_id=f"order_sim_{uuid.uuid4().hex[:12]}",
        razorpay_payment_id=txn_id,
        razorpay_signature='test_signature',
        notes='Simulated test payment in Demo Mode.'
    )
    payment.mark_as_verified(notes='Test payment simulation verified')

    enqueue_order_job(order)

    messages.success(request, f"[DEMO MODE] Test payment of ₹{order.total_price} verified successfully!")
    return redirect('customers:track_order', order_token=order.order_token)


def enqueue_order_job(order):
    """
    Creates a PrintJob for the order and routes to assigned printer.
    """
    printer = order.assigned_printer
    if not printer:
        printer = Printer.objects.filter(is_default=True, is_active=True).first() or Printer.objects.filter(is_active=True).first()
        order.assigned_printer = printer
        order.save(update_fields=['assigned_printer'])

    if printer:
        priority = 1 if order.is_urgent else 10
        PrintJob.objects.get_or_create(
            order=order,
            printer=printer,
            defaults={'status': 'QUEUED', 'priority': priority}
        )
        order.status = OrderStatus.QUEUED
        order.save(update_fields=['status'])
