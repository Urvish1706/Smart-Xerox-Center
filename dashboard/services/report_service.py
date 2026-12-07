import io
import csv
from datetime import datetime, timedelta
from decimal import Decimal
from django.utils import timezone
from django.db.models import Sum, Count, Avg, Q
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from printing.models import PrintOrder, PrintJob, Printer, PaperSize
from payments.models import Payment
from customers.models import Customer


class AnalyticsReportService:
    @staticmethod
    def get_dashboard_kpis():
        now = timezone.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

        # Orders counts
        total_orders = PrintOrder.objects.count()
        today_orders = PrintOrder.objects.filter(created_at__gte=today_start).count()
        pending_orders = PrintOrder.objects.filter(status__in=['PENDING_PAYMENT', 'PAID', 'QUEUED']).count()
        printing_orders = PrintOrder.objects.filter(status='PRINTING').count()
        completed_orders = PrintOrder.objects.filter(status__in=['READY', 'DELIVERED']).count()

        # Revenue
        total_revenue = PrintOrder.objects.filter(payment_status='PAID').aggregate(
            total=Sum('total_price')
        )['total'] or Decimal('0.00')

        today_revenue = PrintOrder.objects.filter(
            payment_status='PAID',
            created_at__gte=today_start
        ).aggregate(total=Sum('total_price'))['total'] or Decimal('0.00')

        pending_payments = PrintOrder.objects.filter(payment_status='PENDING').aggregate(
            total=Sum('total_price')
        )['total'] or Decimal('0.00')

        total_customers = Customer.objects.count()
        active_printers = Printer.objects.filter(status='ONLINE', is_active=True).count()

        return {
            'total_orders': total_orders,
            'today_orders': today_orders,
            'pending_orders': pending_orders,
            'printing_orders': printing_orders,
            'completed_orders': completed_orders,
            'total_revenue': float(total_revenue),
            'today_revenue': float(today_revenue),
            'pending_payments': float(pending_payments),
            'total_customers': total_customers,
            'active_printers': active_printers,
        }

    @staticmethod
    def get_chart_analytics():
        now = timezone.now()
        # 1. Last 7 Days Daily Sales
        days_labels = []
        daily_revenue = []
        daily_orders_count = []
        for i in range(6, -1, -1):
            day_dt = now - timedelta(days=i)
            start = day_dt.replace(hour=0, minute=0, second=0, microsecond=0)
            end = day_dt.replace(hour=23, minute=59, second=59, microsecond=999999)
            rev = PrintOrder.objects.filter(
                payment_status='PAID',
                created_at__range=(start, end)
            ).aggregate(s=Sum('total_price'))['s'] or 0
            cnt = PrintOrder.objects.filter(created_at__range=(start, end)).count()
            days_labels.append(day_dt.strftime('%a, %d %b'))
            daily_revenue.append(float(rev))
            daily_orders_count.append(cnt)

        # 2. Colour vs B&W Printing Ratio
        bw_count = PrintOrder.objects.filter(color_mode='BW').count()
        colour_count = PrintOrder.objects.filter(color_mode='COLOUR').count()

        # 3. Payment Method Distribution
        payment_methods = Payment.objects.filter(status='PAID').values('payment_method').annotate(
            count=Count('id'),
            total=Sum('amount')
        )
        method_labels = []
        method_counts = []
        for pm in payment_methods:
            method_labels.append(dict(Payment.payment_method.field.choices).get(pm['payment_method'], pm['payment_method']))
            method_counts.append(pm['count'])

        # 4. Popular Finishing Services
        spiral_cnt = PrintOrder.objects.filter(binding='SPIRAL').count()
        lamination_cnt = PrintOrder.objects.filter(lamination=True).count()
        urgent_cnt = PrintOrder.objects.filter(is_urgent=True).count()

        return {
            'daily_sales': {
                'labels': days_labels,
                'revenue': daily_revenue,
                'orders': daily_orders_count
            },
            'color_ratio': {
                'labels': ['Black & White', 'Colour'],
                'data': [bw_count, colour_count]
            },
            'payment_methods': {
                'labels': method_labels or ['Razorpay Online', 'UPI QR', 'Cash'],
                'data': method_counts or [0, 0, 0]
            },
            'popular_services': {
                'labels': ['Spiral Binding', 'Lamination', 'Urgent Rush'],
                'data': [spiral_cnt, lamination_cnt, urgent_cnt]
            }
        }

    @classmethod
    def export_orders_excel(cls, queryset=None):
        """
        Exports orders queryset to formatted Excel workbook (.xlsx).
        """
        if queryset is None:
            queryset = PrintOrder.objects.all().select_related('customer', 'paper_size', 'assigned_printer')

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Print Orders"

        # Headers
        headers = [
            "Order ID", "Date", "Customer", "Phone", "Paper Size",
            "Color Mode", "Sides", "Pages", "Copies", "Binding",
            "Lamination", "Urgent", "Subtotal (Rs)", "Tax (Rs)",
            "Total (Rs)", "Payment Status", "Order Status"
        ]
        ws.append(headers)

        # Header styling
        header_fill = PatternFill(start_color="2B1055", end_color="2B1055", fill_type="solid")
        header_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")

        for col_idx, col_name in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        thin_border = Border(
            left=Side(style='thin', color='DDDDDD'),
            right=Side(style='thin', color='DDDDDD'),
            top=Side(style='thin', color='DDDDDD'),
            bottom=Side(style='thin', color='DDDDDD')
        )

        for row_idx, order in enumerate(queryset, start=2):
            ws.append([
                order.order_id,
                order.created_at.strftime('%Y-%m-%d %H:%M'),
                order.customer.full_name if order.customer else "Guest",
                order.customer.phone if order.customer else "-",
                order.paper_size.name if order.paper_size else "A4",
                order.get_color_mode_display(),
                order.get_print_side_display(),
                order.base_pages_count,
                order.copies,
                order.get_binding_display(),
                "Yes" if order.lamination else "No",
                "Yes" if order.is_urgent else "No",
                float(order.subtotal),
                float(order.tax_amount),
                float(order.total_price),
                order.get_payment_status_display(),
                order.get_status_display()
            ])

            for c in range(1, len(headers) + 1):
                ws.cell(row=row_idx, column=c).border = thin_border

        # Adjust column widths
        for col in ws.columns:
            max_len = max(len(str(cell.value or '')) for cell in col)
            col_letter = openpyxl.utils.get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = max(max_len + 3, 12)

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        return output.getvalue()

    @classmethod
    def export_orders_csv(cls, queryset=None):
        if queryset is None:
            queryset = PrintOrder.objects.all().select_related('customer', 'paper_size')

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Order ID", "Date", "Customer", "Phone", "Paper Size",
            "Color Mode", "Sides", "Copies", "Total Price", "Payment Status", "Status"
        ])

        for order in queryset:
            writer.writerow([
                order.order_id,
                order.created_at.strftime('%Y-%m-%d %H:%M'),
                order.customer.full_name if order.customer else "Guest",
                order.customer.phone if order.customer else "",
                order.paper_size.name if order.paper_size else "A4",
                order.get_color_mode_display(),
                order.get_print_side_display(),
                order.copies,
                str(order.total_price),
                order.get_payment_status_display(),
                order.get_status_display()
            ])

        return output.getvalue().encode('utf-8')
