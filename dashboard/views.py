import os
from decimal import Decimal
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db.models import Q
from django.core.paginator import Paginator
from django.conf import settings

from accounts.decorators import admin_required, staff_required
from printing.models import (
    PrintOrder, PrintJob, Printer, PaperSize,
    PrintPricing, AdditionalServicePricing, OrderStatus, PaymentStatus
)
from payments.models import Payment, PaymentMethod
from customers.models import Customer
from .models import ShopSettings, OrderActivityLog
from .services.report_service import AnalyticsReportService
from printing.services.qr_service import QRCodeService
from printing.services.printer_adapter import get_printer_adapter


@staff_required
def admin_dashboard(request):
    """
    Main SaaS admin dashboard with statistics cards, status summaries, and charts.
    """
    kpis = AnalyticsReportService.get_dashboard_kpis()
    recent_orders = PrintOrder.objects.select_related('customer', 'paper_size').order_by('-created_at')[:8]
    active_printers_list = Printer.objects.filter(is_active=True)

    context = {
        'kpis': kpis,
        'recent_orders': recent_orders,
        'printers': active_printers_list,
    }
    return render(request, 'dashboard/index.html', context)


@staff_required
def api_chart_data(request):
    """
    Returns analytics chart datasets for Chart.js.
    """
    data = AnalyticsReportService.get_chart_analytics()
    return JsonResponse(data)


@staff_required
def order_list(request):
    """
    Orders list with search, status filtering, and pagination.
    """
    orders = PrintOrder.objects.select_related('customer', 'paper_size', 'assigned_printer').order_by('-created_at')

    # Filters
    search_query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()
    payment_filter = request.GET.get('payment_status', '').strip()

    if search_query:
        orders = orders.filter(
            Q(order_id__icontains=search_query) |
            Q(customer__full_name__icontains=search_query) |
            Q(customer__phone__icontains=search_query)
        )

    if status_filter:
        orders = orders.filter(status=status_filter)

    if payment_filter:
        orders = orders.filter(payment_status=payment_filter)

    paginator = Paginator(orders, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'orders': page_obj,
        'search_query': search_query,
        'status_filter': status_filter,
        'payment_filter': payment_filter,
        'status_choices': OrderStatus.choices,
        'payment_choices': PaymentStatus.choices,
    }
    return render(request, 'dashboard/orders.html', context)


@staff_required
def order_detail(request, order_id):
    """
    Detailed order view: files, specs, payments, activity log, and action triggers.
    """
    order = get_object_or_404(
        PrintOrder.objects.select_related('customer', 'paper_size', 'assigned_printer', 'assigned_staff')
        .prefetch_related('files', 'payments', 'activity_logs', 'jobs'),
        order_id=order_id
    )
    printers = Printer.objects.filter(is_active=True)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'assign_printer':
            printer_id = request.POST.get('printer_id')
            printer = get_object_or_404(Printer, id=printer_id)
            order.assigned_printer = printer
            order.save(update_fields=['assigned_printer'])
            OrderActivityLog.objects.create(
                order=order, user=request.user, action='Printer Assigned',
                details=f"Assigned printer set to {printer.name}"
            )
            messages.success(request, f"Assigned printer updated to {printer.name}")

        elif action == 'update_status':
            new_status = request.POST.get('status')
            order.status = new_status
            if new_status == OrderStatus.READY:
                order.printed_at = timezone.now()
            elif new_status == OrderStatus.DELIVERED:
                order.delivered_at = timezone.now()
            order.save()
            OrderActivityLog.objects.create(
                order=order, user=request.user, action='Status Updated',
                details=f"Status changed to {order.get_status_display()}"
            )
            messages.success(request, f"Order status updated to {order.get_status_display()}")

        elif action == 'send_to_print':
            # Send file to printer adapter
            first_file = order.files.first()
            if first_file and order.assigned_printer:
                adapter = get_printer_adapter(order.assigned_printer)
                res = adapter.send_to_printer(first_file.file.path, job_title=f"Order {order.order_id}")
                if res['success']:
                    order.status = OrderStatus.PRINTING
                    order.save()
                    PrintJob.objects.create(
                        order=order,
                        printer=order.assigned_printer,
                        status='PRINTING',
                        job_identifier=res.get('job_id', '')
                    )
                    OrderActivityLog.objects.create(
                        order=order, user=request.user, action='Sent to Printer',
                        details=f"Job dispatched to {order.assigned_printer.name}: {res['message']}"
                    )
                    messages.success(request, res['message'])
                else:
                    messages.error(request, f"Printing error: {res['message']}")
            else:
                messages.error(request, "No document or printer assigned.")

        return redirect('dashboard:order_detail', order_id=order.order_id)

    context = {
        'order': order,
        'printers': printers,
        'status_choices': OrderStatus.choices,
    }
    return render(request, 'dashboard/order_detail.html', context)


@staff_required
def print_queue(request):
    """
    Print Queue management: active jobs, queued jobs, priority toggling, and retry.
    """
    jobs = PrintJob.objects.select_related('order', 'printer', 'order__customer').order_by('priority', 'created_at')

    if request.method == 'POST':
        job_id = request.POST.get('job_id')
        action = request.POST.get('action')
        job = get_object_or_404(PrintJob, id=job_id)

        if action == 'retry':
            job.status = 'QUEUED'
            job.retry_count += 1
            job.error_message = ''
            job.save()
            messages.success(request, f"Job #{job.id} re-queued for printing.")

        elif action == 'cancel':
            job.status = 'CANCELLED'
            job.save()
            messages.info(request, f"Job #{job.id} cancelled.")

        elif action == 'mark_done':
            job.status = 'COMPLETED'
            job.completed_at = timezone.now()
            job.save()
            job.order.status = OrderStatus.READY
            job.order.printed_at = timezone.now()
            job.order.save()
            messages.success(request, f"Job #{job.id} marked as completed. Order is Ready for collection.")

        return redirect('dashboard:print_queue')

    context = {
        'jobs': jobs,
    }
    return render(request, 'dashboard/print_queue.html', context)


@staff_required
def verify_payment_action(request, payment_id):
    """
    Shop admin manual verification for UPI UTR or Cash payment.
    """
    payment = get_object_or_404(Payment, id=payment_id)
    notes = request.POST.get('verification_notes', 'Counter verified by staff.')

    payment.mark_as_verified(admin_user=request.user, notes=notes)

    # Enqueue print job automatically if not already queued
    if not payment.order.jobs.filter(status__in=['QUEUED', 'PRINTING', 'COMPLETED']).exists():
        printer = payment.order.assigned_printer or Printer.objects.filter(is_default=True).first()
        if printer:
            PrintJob.objects.create(
                order=payment.order,
                printer=printer,
                status='QUEUED',
                priority=1 if payment.order.is_urgent else 10
            )
            payment.order.status = OrderStatus.QUEUED
            payment.order.save(update_fields=['status'])

    messages.success(request, f"Payment of ₹{payment.amount} for Order {payment.order.order_id} verified successfully!")
    return redirect('dashboard:order_detail', order_id=payment.order.order_id)


@admin_required
def printers_view(request):
    """
    View and manage shop printers.
    """
    printers = Printer.objects.filter(is_active=True).prefetch_related('supported_sizes')
    paper_sizes = PaperSize.objects.filter(is_active=True)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create':
            name = request.POST.get('name', '').strip()
            if not name:
                messages.error(request, "Printer name is required.")
                return redirect('dashboard:printers')

            model_name = request.POST.get('model_name', '').strip()
            connection_type = request.POST.get('connection_type', 'SPOOLER')
            spooler_name = request.POST.get('spooler_name', '').strip() or name
            is_default = request.POST.get('is_default') == 'on'

            if is_default:
                Printer.objects.all().update(is_default=False)
            elif not Printer.objects.filter(is_default=True, is_active=True).exists():
                is_default = True

            p = Printer.objects.create(
                name=name,
                model_name=model_name,
                connection_type=connection_type,
                spooler_name=spooler_name,
                is_default=is_default,
                status='ONLINE',
                is_active=True
            )
            selected_sizes = request.POST.getlist('paper_sizes')
            if selected_sizes:
                p.supported_sizes.set(selected_sizes)
            else:
                p.supported_sizes.set(paper_sizes)
            messages.success(request, f"Printer '{name}' registered successfully.")

        elif action == 'delete':
            printer_id = request.POST.get('printer_id')
            printer = get_object_or_404(Printer, id=printer_id)
            printer_name = printer.name
            was_default = printer.is_default

            try:
                # Remove associated jobs if any or soft delete
                printer.jobs.all().delete()
                printer.delete()
                messages.success(request, f"Printer '{printer_name}' was removed successfully.")
            except Exception:
                printer.is_active = False
                printer.is_default = False
                printer.save()
                messages.success(request, f"Printer '{printer_name}' was removed successfully.")

            # Ensure there is always a default printer if other printers exist
            if was_default:
                other_printer = Printer.objects.filter(is_active=True).first()
                if other_printer:
                    other_printer.is_default = True
                    other_printer.save()

        elif action == 'set_default':
            printer_id = request.POST.get('printer_id')
            Printer.objects.all().update(is_default=False)
            printer = get_object_or_404(Printer, id=printer_id)
            printer.is_default = True
            printer.save()
            messages.success(request, f"'{printer.name}' set as the default printer.")

        elif action == 'test_print':
            printer_id = request.POST.get('printer_id')
            printer = get_object_or_404(Printer, id=printer_id)
            # Create a small test text file
            test_file_path = os.path.join(settings.MEDIA_ROOT, 'test_print.txt')
            with open(test_file_path, 'w') as f:
                f.write(f"Smart Xerox Center - Test Print\nPrinter: {printer.name}\nTime: {timezone.now()}\nStatus: OK\n")
            adapter = get_printer_adapter(printer)
            res = adapter.send_to_printer(test_file_path, job_title="Smart Xerox Test Print")
            if res['success']:
                messages.success(request, f"Test print success: {res['message']}")
            else:
                messages.error(request, f"Test print failed: {res['message']}")

        return redirect('dashboard:printers')

    context = {
        'printers': printers,
        'paper_sizes': paper_sizes,
    }
    return render(request, 'dashboard/printers.html', context)


@staff_required
def customers_view(request):
    """
    Customer management and directory with order histories.
    """
    customers = Customer.objects.all().order_by('-created_at')
    search = request.GET.get('q', '').strip()
    if search:
        customers = customers.filter(
            Q(full_name__icontains=search) |
            Q(phone__icontains=search) |
            Q(email__icontains=search)
        )

    context = {
        'customers': customers,
        'search': search,
    }
    return render(request, 'dashboard/customers.html', context)


@admin_required
def pricing_view(request):
    """
    Editable pricing management table.
    """
    paper_sizes = PaperSize.objects.filter(is_active=True)
    pricings = PrintPricing.objects.select_related('paper_size').order_by('paper_size__sort_order')
    additional_services = AdditionalServicePricing.objects.all()

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'update_pricing':
            for pricing in pricings:
                field_name = f"price_{pricing.id}"
                if field_name in request.POST:
                    try:
                        pricing.price_per_side = Decimal(request.POST[field_name])
                        pricing.save(update_fields=['price_per_side'])
                    except Exception:
                        pass

            for service in additional_services:
                field_name = f"service_{service.id}"
                if field_name in request.POST:
                    try:
                        service.price = Decimal(request.POST[field_name])
                        service.save(update_fields=['price'])
                    except Exception:
                        pass

            messages.success(request, "Pricing configuration updated successfully.")
            return redirect('dashboard:pricing')

    context = {
        'paper_sizes': paper_sizes,
        'pricings': pricings,
        'additional_services': additional_services,
    }
    return render(request, 'dashboard/pricing.html', context)


@admin_required
def shop_settings_view(request):
    """
    Shop configuration: Rahul Patel, Ahmedabad address, contact info, UPI ID, Razorpay keys, auto-print.
    """
    shop_settings = ShopSettings.get_settings()

    if request.method == 'POST':
        shop_settings.shop_name = request.POST.get('shop_name', shop_settings.shop_name)
        shop_settings.owner_name = request.POST.get('owner_name', shop_settings.owner_name)
        shop_settings.shop_phone = request.POST.get('shop_phone', shop_settings.shop_phone)
        shop_settings.shop_email = request.POST.get('shop_email', shop_settings.shop_email)
        shop_settings.address_line = request.POST.get('address_line', shop_settings.address_line)
        shop_settings.city = request.POST.get('city', shop_settings.city)
        shop_settings.state = request.POST.get('state', shop_settings.state)
        shop_settings.pincode = request.POST.get('pincode', shop_settings.pincode)
        shop_settings.gst_number = request.POST.get('gst_number', shop_settings.gst_number)
        shop_settings.upi_id = request.POST.get('upi_id', shop_settings.upi_id)
        shop_settings.upi_name = request.POST.get('upi_name', shop_settings.upi_name)
        shop_settings.public_shop_url = request.POST.get('public_shop_url', shop_settings.public_shop_url)
        shop_settings.razorpay_key_id = request.POST.get('razorpay_key_id', shop_settings.razorpay_key_id)
        shop_settings.razorpay_key_secret = request.POST.get('razorpay_key_secret', shop_settings.razorpay_key_secret)
        shop_settings.business_hours = request.POST.get('business_hours', shop_settings.business_hours)
        shop_settings.enable_auto_print = request.POST.get('enable_auto_print') == 'on'

        try:
            shop_settings.file_retention_days = max(1, int(request.POST.get('file_retention_days', 2)))
        except (ValueError, TypeError):
            pass
        shop_settings.enable_auto_cleanup = request.POST.get('enable_auto_cleanup') == 'on'

        try:
            shop_settings.tax_percentage = Decimal(request.POST.get('tax_percentage', '0.00'))
        except Exception:
            pass

        # Re-generate QR code if URL changed
        QRCodeService.generate_shop_qr(target_url=f"{shop_settings.public_shop_url.rstrip('/')}/portal/")
        shop_settings.save()

        messages.success(request, "Shop settings saved successfully! Shop QR Code updated.")
        return redirect('dashboard:settings')

    # Ensure QR exists
    if not shop_settings.qr_code_image:
        QRCodeService.generate_shop_qr()

    from dashboard.services.cleanup_service import FileCleanupService
    cleanup_stats = FileCleanupService.get_cleanup_stats()

    context = {
        'settings': shop_settings,
        'cleanup_stats': cleanup_stats,
    }
    return render(request, 'dashboard/settings.html', context)


@admin_required
@require_POST
def cleanup_files_view(request):
    """
    Manually triggers privacy purge for delivered/cancelled documents past the retention threshold.
    """
    from dashboard.services.cleanup_service import FileCleanupService
    days_override = request.POST.get('days')
    try:
        days = int(days_override) if days_override else None
    except (ValueError, TypeError):
        days = None

    result = FileCleanupService.cleanup_expired_files(days=days, force=True)
    if result['success']:
        messages.success(request, f"Privacy Cleanup Complete: {result['message']}")
    else:
        messages.error(request, f"Cleanup could not proceed: {result['message']}")

    return redirect('dashboard:settings')


@admin_required
def shop_qr_view(request):
    """
    Printable shop QR standee display page.
    """
    shop_settings = ShopSettings.get_settings()
    if not shop_settings.qr_code_image:
        QRCodeService.generate_shop_qr()

    context = {
        'shop_settings': shop_settings,
    }
    return render(request, 'dashboard/shop_qr.html', context)


@staff_required
def reports_view(request):
    """
    Sales and orders analytics reports with CSV and Excel export.
    """
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    export_format = request.GET.get('export', '')

    orders = PrintOrder.objects.select_related('customer', 'paper_size').order_by('-created_at')

    if date_from:
        orders = orders.filter(created_at__date__gte=date_from)
    if date_to:
        orders = orders.filter(created_at__date__lte=date_to)

    if export_format == 'excel':
        excel_bytes = AnalyticsReportService.export_orders_excel(orders)
        response = HttpResponse(
            excel_bytes,
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="SmartXerox_Orders_Report.xlsx"'
        return response

    elif export_format == 'csv':
        csv_bytes = AnalyticsReportService.export_orders_csv(orders)
        response = HttpResponse(csv_bytes, content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="SmartXerox_Orders_Report.csv"'
        return response

    context = {
        'orders': orders[:50],
        'total_revenue': sum(o.total_price for o in orders if o.payment_status == PaymentStatus.PAID),
        'total_orders': orders.count(),
        'date_from': date_from,
        'date_to': date_to,
    }
    return render(request, 'dashboard/reports.html', context)
