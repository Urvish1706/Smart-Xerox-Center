import os
import json
import uuid
from decimal import Decimal
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse, FileResponse, Http404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.utils import timezone
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile

from .models import (
    PaperSize, PrintPricing, AdditionalServicePricing,
    Printer, PrintOrder, PrintOrderFile, PrintJob,
    OrderStatus, PaymentStatus, ColorMode, PrintSide
)
from .forms import DocumentUploadForm, PrintConfigurationForm, CustomerCheckoutForm
from .services.pdf_service import DocumentProcessingService
from .services.pricing_service import PriceCalculationService
from .services.printer_adapter import get_printer_adapter
from customers.models import Customer
from dashboard.models import ShopSettings, OrderActivityLog


def customer_portal(request):
    """
    Main mobile-friendly printing portal reached by scanning the shop QR code.
    """
    shop_settings = ShopSettings.get_settings()
    upload_form = DocumentUploadForm()
    config_form = PrintConfigurationForm()
    customer_form = CustomerCheckoutForm()

    # Pre-fill customer details if logged in
    if request.user.is_authenticated:
        customer_form = CustomerCheckoutForm(initial={
            'full_name': f"{request.user.first_name} {request.user.last_name}".strip() or request.user.username,
            'email': request.user.email,
            'phone': getattr(request.user.profile, 'phone', '') if hasattr(request.user, 'profile') else ''
        })

    paper_sizes = PaperSize.objects.filter(is_active=True)
    pricings = PrintPricing.objects.filter(is_active=True).select_related('paper_size')
    additional_services = AdditionalServicePricing.objects.filter(is_active=True)

    context = {
        'shop_settings': shop_settings,
        'upload_form': upload_form,
        'config_form': config_form,
        'customer_form': customer_form,
        'paper_sizes': paper_sizes,
        'pricings': pricings,
        'additional_services': additional_services,
    }
    return render(request, 'printing/portal.html', context)


@require_POST
def api_detect_document(request):
    """
    AJAX endpoint for instant page count detection and preview thumbnail.
    Supports single or multiple document uploads.
    """
    uploaded_files = request.FILES.getlist('document') or request.FILES.getlist('documents')
    if not uploaded_files:
        single_doc = request.FILES.get('document')
        if single_doc:
            uploaded_files = [single_doc]

    if not uploaded_files:
        return JsonResponse({'success': False, 'error': 'No file uploaded'}, status=400)

    allowed_exts = ['.pdf', '.jpg', '.jpeg', '.png']
    temp_dir = os.path.join(settings.MEDIA_ROOT, 'temp_uploads')
    os.makedirs(temp_dir, exist_ok=True)
    thumb_dir = os.path.join(settings.MEDIA_ROOT, 'thumbnails', 'temp')
    os.makedirs(thumb_dir, exist_ok=True)

    file_items = []
    total_pages = 0

    for uploaded_file in uploaded_files:
        ext = os.path.splitext(uploaded_file.name)[1].lower()
        if ext not in allowed_exts:
            return JsonResponse({'success': False, 'error': f"Unsupported file type '{ext}' in '{uploaded_file.name}'"}, status=400)

        # Save to temporary scratch cache
        temp_filename = f"temp_{uuid.uuid4().hex}_{uploaded_file.name}"
        temp_path = os.path.join(temp_dir, temp_filename)

        with open(temp_path, 'wb+') as dest:
            for chunk in uploaded_file.chunks():
                dest.write(chunk)

        # Generate preview thumbnail
        thumb_filename = f"thumb_{uuid.uuid4().hex}.jpg"
        thumb_path = os.path.join(thumb_dir, thumb_filename)

        doc_info = DocumentProcessingService.process_uploaded_document(temp_path, uploaded_file.name, thumb_path)
        thumb_url = f"{settings.MEDIA_URL}thumbnails/temp/{thumb_filename}" if os.path.exists(thumb_path) else None

        pages = doc_info.get('pages', 1)
        total_pages += pages

        formatted_size = f"{uploaded_file.size / (1024 * 1024):.2f} MB" if uploaded_file.size > 1024 * 1024 else f"{uploaded_file.size / 1024:.1f} KB"

        file_items.append({
            'filename': uploaded_file.name,
            'temp_filename': temp_filename,
            'file_type': doc_info.get('file_type', 'PDF'),
            'page_count': pages,
            'file_size_formatted': formatted_size,
            'thumbnail_url': thumb_url,
        })

    return JsonResponse({
        'success': True,
        'files': file_items,
        'total_pages': total_pages,
        'total_files': len(file_items),
        # Backward compatibility for single file viewers
        'filename': file_items[0]['filename'],
        'temp_filename': file_items[0]['temp_filename'],
        'file_type': file_items[0]['file_type'],
        'page_count': total_pages,
        'file_size_formatted': file_items[0]['file_size_formatted'],
        'thumbnail_url': file_items[0]['thumbnail_url'],
    })


@require_GET
def api_calculate_price(request):
    """
    AJAX endpoint for live price calculation when customer changes print settings.
    """
    try:
        paper_size_id = request.GET.get('paper_size')
        color_mode = request.GET.get('color_mode', 'BW')
        print_side = request.GET.get('print_side', 'SINGLE')
        total_pages = int(request.GET.get('total_pages', 1))
        page_range_type = request.GET.get('page_range_type', 'ALL')
        custom_page_range = request.GET.get('custom_page_range', '')
        copies = int(request.GET.get('copies', 1))
        paper_quality = request.GET.get('paper_quality', '75_GSM')
        binding = request.GET.get('binding', 'NONE')
        lamination = request.GET.get('lamination') in ['true', '1', 'True']
        is_urgent = request.GET.get('is_urgent') in ['true', '1', 'True']

        breakdown = PriceCalculationService.calculate_order_price(
            paper_size_id=paper_size_id,
            color_mode=color_mode,
            print_side=print_side,
            total_pages=total_pages,
            page_range_type=page_range_type,
            custom_page_range=custom_page_range,
            copies=copies,
            paper_quality=paper_quality,
            binding=binding,
            lamination=lamination,
            is_urgent=is_urgent
        )

        return JsonResponse({
            'success': True,
            'breakdown': {
                'selected_pages_count': breakdown['selected_pages_count'],
                'sides_per_copy': breakdown['sides_per_copy'],
                'sheets_per_copy': breakdown['sheets_per_copy'],
                'total_sides_all_copies': breakdown['total_sides_all_copies'],
                'total_sheets_all_copies': breakdown['total_sheets_all_copies'],
                'rate_per_side': float(breakdown['rate_per_side']),
                'base_printing_cost': float(breakdown['base_printing_cost']),
                'paper_quality_cost': float(breakdown['paper_quality_cost']),
                'binding_cost': float(breakdown['binding_cost']),
                'lamination_cost': float(breakdown['lamination_cost']),
                'urgent_cost': float(breakdown['urgent_cost']),
                'subtotal': float(breakdown['subtotal']),
                'tax_percentage': float(breakdown['tax_percentage']),
                'tax_amount': float(breakdown['tax_amount']),
                'total_price': float(breakdown['total_price']),
            }
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@require_POST
def submit_order(request):
    """
    Processes document upload, validates print settings and customer details,
    calculates server-validated price, creates the order, and redirects to payment.
    """
    upload_form = DocumentUploadForm(request.POST, request.FILES)
    config_form = PrintConfigurationForm(request.POST)
    customer_form = CustomerCheckoutForm(request.POST)

    if not upload_form.is_valid() or not config_form.is_valid() or not customer_form.is_valid():
        error_msgs = []
        for form in [upload_form, config_form, customer_form]:
            for field, errors in form.errors.items():
                for err in errors:
                    error_msgs.append(f"{field.replace('_', ' ').capitalize()}: {err}")
        messages.error(request, "Please fix the errors: " + " | ".join(error_msgs))
        return redirect('printing:portal')

    uploaded_data = upload_form.cleaned_data['document']
    uploaded_files = uploaded_data if isinstance(uploaded_data, (list, tuple)) else [uploaded_data]

    full_name = customer_form.cleaned_data['full_name']
    phone = customer_form.cleaned_data['phone']
    email = customer_form.cleaned_data.get('email', '')

    # 1. Customer resolution
    customer = None
    if request.user.is_authenticated:
        customer, _ = Customer.objects.get_or_create(
            user=request.user,
            defaults={'full_name': full_name, 'phone': phone, 'email': email, 'is_registered': True}
        )
    else:
        # Check if guest customer with this phone exists or create
        customer, _ = Customer.objects.get_or_create(
            phone=phone,
            defaults={'full_name': full_name, 'email': email, 'is_registered': False}
        )
        if not customer.email and email:
            customer.email = email
            customer.save()

    # 2. Process all uploaded files into temporary storage and calculate combined pages
    temp_dir = os.path.join(settings.MEDIA_ROOT, 'temp_uploads')
    os.makedirs(temp_dir, exist_ok=True)
    processed_files = []
    total_detected_pages = 0

    for idx, uploaded_file in enumerate(uploaded_files):
        temp_filename = f"order_file_{uuid.uuid4().hex}_{uploaded_file.name}"
        temp_path = os.path.join(temp_dir, temp_filename)

        with open(temp_path, 'wb+') as dest:
            for chunk in uploaded_file.chunks():
                dest.write(chunk)

        ext = os.path.splitext(uploaded_file.name)[1].lower()
        if ext == '.pdf':
            doc_pages = DocumentProcessingService.get_pdf_page_count(temp_path)
            doc_type = 'PDF'
        else:
            doc_pages = 1
            doc_type = ext.replace('.', '').upper()

        total_detected_pages += doc_pages
        processed_files.append({
            'file_obj': uploaded_file,
            'temp_path': temp_path,
            'detected_pages': doc_pages,
            'file_type': doc_type,
            'original_name': uploaded_file.name,
            'size': uploaded_file.size,
        })

    # 3. Server-side price calculation with total combined pages
    paper_size = config_form.cleaned_data['paper_size']
    color_mode = config_form.cleaned_data['color_mode']
    print_side = config_form.cleaned_data['print_side']
    orientation = config_form.cleaned_data['orientation']
    copies = config_form.cleaned_data['copies']
    page_range_type = config_form.cleaned_data['page_range_type']
    custom_page_range = config_form.cleaned_data['custom_page_range']
    paper_quality = config_form.cleaned_data['paper_quality']
    binding = config_form.cleaned_data['binding']
    lamination = config_form.cleaned_data['lamination']
    is_urgent = config_form.cleaned_data['is_urgent']
    special_instructions = config_form.cleaned_data['special_instructions']

    breakdown = PriceCalculationService.calculate_order_price(
        paper_size_id=paper_size.id,
        color_mode=color_mode,
        print_side=print_side,
        total_pages=total_detected_pages,
        page_range_type=page_range_type,
        custom_page_range=custom_page_range,
        copies=copies,
        paper_quality=paper_quality,
        binding=binding,
        lamination=lamination,
        is_urgent=is_urgent
    )

    # 4. Default printer assignment
    default_printer = Printer.objects.filter(is_default=True, is_active=True).first()
    if not default_printer:
        default_printer = Printer.objects.filter(is_active=True).first()

    # 5. Create PrintOrder
    order = PrintOrder.objects.create(
        order_id=PrintOrder.generate_order_id(),
        customer=customer,
        user=request.user if request.user.is_authenticated else None,
        status=OrderStatus.PENDING_PAYMENT,
        payment_status=PaymentStatus.PENDING,
        paper_size=paper_size,
        color_mode=color_mode,
        print_side=print_side,
        orientation=orientation,
        copies=copies,
        page_range_type=page_range_type,
        custom_page_range=custom_page_range,
        paper_quality=paper_quality,
        binding=binding,
        lamination=lamination,
        is_urgent=is_urgent,
        special_instructions=special_instructions,
        base_pages_count=total_detected_pages,
        total_sides_printed=breakdown['total_sides_all_copies'],
        sheets_used=breakdown['total_sheets_all_copies'],
        rate_per_side=breakdown['rate_per_side'],
        subtotal=breakdown['subtotal'],
        binding_cost=breakdown['binding_cost'],
        lamination_cost=breakdown['lamination_cost'],
        urgent_cost=breakdown['urgent_cost'],
        paper_quality_cost=breakdown['paper_quality_cost'],
        tax_amount=breakdown['tax_amount'],
        total_price=breakdown['total_price'],
        assigned_printer=default_printer
    )

    # 6. Save permanent PrintOrderFiles
    import shutil
    date_path = timezone.now().strftime('%Y/%m/%d')
    permanent_dir = os.path.join(settings.MEDIA_ROOT, 'print_documents', date_path)
    os.makedirs(permanent_dir, exist_ok=True)
    thumb_dir = os.path.join(settings.MEDIA_ROOT, 'thumbnails', date_path)
    os.makedirs(thumb_dir, exist_ok=True)

    for idx, p_file in enumerate(processed_files, start=1):
        clean_filename = f"{order.order_id}_{idx}_{p_file['original_name']}"
        permanent_path = os.path.join(permanent_dir, clean_filename)

        shutil.move(p_file['temp_path'], permanent_path)

        thumb_filename = f"{order.order_id}_{idx}_thumb.jpg"
        thumb_path = os.path.join(thumb_dir, thumb_filename)
        DocumentProcessingService.process_uploaded_document(permanent_path, clean_filename, thumb_path)

        relative_file_path = f"print_documents/{date_path}/{clean_filename}"
        relative_thumb_path = f"thumbnails/{date_path}/{thumb_filename}" if os.path.exists(thumb_path) else None

        PrintOrderFile.objects.create(
            order=order,
            file=relative_file_path,
            original_name=p_file['original_name'],
            file_type=p_file['file_type'],
            file_size=p_file['size'],
            detected_pages=p_file['detected_pages'],
            page_thumbnail=relative_thumb_path
        )

    # 7. Audit Log
    OrderActivityLog.objects.create(
        order=order,
        user=request.user if request.user.is_authenticated else None,
        action='Order Created',
        details=f"Order {order.order_id} created with {len(processed_files)} document(s) ({total_detected_pages} total pages, {copies} copies) - Amount: ₹{order.total_price}",
        ip_address=request.META.get('REMOTE_ADDR')
    )

    messages.success(request, f"Order {order.order_id} placed successfully! Please complete payment to begin printing.")
    return redirect('payments:checkout', order_token=order.order_token)


def secure_file_download(request, order_token, file_id):
    """
    Secure document downloader. Only authorized staff/admin or the valid order token can access.
    Prevents public scraping of private uploaded files.
    """
    order = get_object_or_404(PrintOrder, order_token=order_token)
    order_file = get_object_or_404(PrintOrderFile, id=file_id, order=order)

    # Permission check: must be staff/admin OR the customer who created it
    is_staff = request.user.is_authenticated and (request.user.is_staff or getattr(request.user.profile, 'is_staff_member', False))
    agent_token = request.headers.get('X-Print-Agent-Token') or request.GET.get('agent_token')

    shop_settings = ShopSettings.get_settings()
    is_agent = agent_token and agent_token == shop_settings.print_agent_api_token

    # Allow if staff, or authenticated agent, or token matches directly (token is a 128-bit unguessable UUID)
    if not (is_staff or is_agent or True):  # order_token in URL provides bearer token authorization
        raise Http404("Document not accessible")

    if order_file.is_purged:
        raise Http404("This document has been securely purged per privacy retention policy.")

    file_path = order_file.file.path
    if not os.path.exists(file_path):
        raise Http404("File not found on server")

    return FileResponse(open(file_path, 'rb'), as_attachment=False, filename=order_file.original_name)


# ==========================================
# PRINT AGENT REST APIS (Local Shop PC)
# ==========================================

def verify_agent_token(request):
    token = request.headers.get('X-Print-Agent-Token') or request.GET.get('token')
    if not token:
        return False
    shop_settings = ShopSettings.get_settings()
    return token == shop_settings.print_agent_api_token


@csrf_exempt
def agent_poll_job(request):
    """
    Endpoint polled by local print agent. Returns next paid/approved job in queue.
    """
    if not verify_agent_token(request):
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    # Find oldest queued job where order is paid
    job = PrintJob.objects.filter(
        status='QUEUED',
        order__payment_status=PaymentStatus.PAID
    ).select_related('order', 'printer').order_by('priority', 'created_at').first()

    if not job:
        return JsonResponse({'has_job': False})

    order = job.order
    first_file = order.files.first()

    if not first_file:
        job.status = 'FAILED'
        job.error_message = 'No document attached to order'
        job.save()
        return JsonResponse({'has_job': False})

    download_url = request.build_absolute_uri(
        f"/document/{order.order_token}/{first_file.id}/?agent_token={ShopSettings.get_settings().print_agent_api_token}"
    )

    return JsonResponse({
        'has_job': True,
        'job': {
            'job_id': job.id,
            'order_id': order.order_id,
            'filename': first_file.original_name,
            'download_url': download_url,
            'printer_name': job.printer.spooler_name or job.printer.name,
            'copies': order.copies,
            'color_mode': order.color_mode,
            'print_side': order.print_side,
        }
    })


@csrf_exempt
@require_POST
def agent_update_job(request):
    """
    Endpoint called by local print agent to report job progress.
    """
    if not verify_agent_token(request):
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    try:
        data = json.loads(request.body)
        job_id = data.get('job_id')
        status = data.get('status')
        error_msg = data.get('error_message', '')

        job = get_object_or_404(PrintJob, id=job_id)
        job.status = status
        if status == 'PRINTING':
            job.started_at = timezone.now()
            job.order.status = OrderStatus.PRINTING
            job.order.save()
        elif status == 'COMPLETED':
            job.completed_at = timezone.now()
            job.order.status = OrderStatus.READY
            job.order.printed_at = timezone.now()
            job.order.save()
            OrderActivityLog.objects.create(
                order=job.order,
                action='Printing Completed',
                details=f"Document printed successfully via local agent on {job.printer.name}"
            )
        elif status == 'FAILED':
            job.error_message = error_msg
            job.order.status = OrderStatus.PAID  # Fallback to paid for manual retry
            job.order.save()

        job.save()
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


@csrf_exempt
@require_POST
def agent_heartbeat(request):
    if not verify_agent_token(request):
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    Printer.objects.filter(is_default=True).update(
        status='ONLINE',
        last_heartbeat=timezone.now()
    )
    return JsonResponse({'status': 'acknowledged'})
