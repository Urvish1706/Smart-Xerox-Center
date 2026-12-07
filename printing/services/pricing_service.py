import math
from decimal import Decimal
from printing.models import (
    PaperSize, PrintPricing, AdditionalServicePricing,
    ColorMode, PrintSide
)
from dashboard.models import ShopSettings
from .pdf_service import DocumentProcessingService


class PriceCalculationService:
    @classmethod
    def calculate_order_price(
        cls,
        paper_size_id,
        color_mode,
        print_side,
        total_pages,
        page_range_type='ALL',
        custom_page_range='',
        copies=1,
        paper_quality='75_GSM',
        binding='NONE',
        lamination=False,
        is_urgent=False,
        discount_amount=Decimal('0.00')
    ):
        """
        Calculates exact price breakdown for a print job using configurable database pricing.
        """
        # Validate inputs
        total_pages = max(1, int(total_pages))
        copies = max(1, int(copies))

        # Selected pages
        if page_range_type == 'CUSTOM' and custom_page_range:
            selected_pages_list = DocumentProcessingService.parse_page_range(custom_page_range, total_pages)
            selected_pages_count = len(selected_pages_list)
        else:
            selected_pages_count = total_pages

        # Sheets and sides calculation
        if print_side == PrintSide.DOUBLE:
            sheets_per_copy = math.ceil(selected_pages_count / 2)
            sides_per_copy = selected_pages_count
        else:
            sheets_per_copy = selected_pages_count
            sides_per_copy = selected_pages_count

        total_sides_all_copies = sides_per_copy * copies
        total_sheets_all_copies = sheets_per_copy * copies

        # Look up price per side
        try:
            pricing_obj = PrintPricing.objects.filter(
                paper_size_id=paper_size_id,
                color_mode=color_mode,
                print_side=print_side,
                is_active=True
            ).first()
            if pricing_obj:
                rate_per_side = pricing_obj.price_per_side
            else:
                # Fallback defaults if not explicitly found
                if color_mode == ColorMode.COLOUR:
                    rate_per_side = Decimal('10.00')
                else:
                    rate_per_side = Decimal('1.50') if print_side == PrintSide.DOUBLE else Decimal('2.00')
        except Exception:
            rate_per_side = Decimal('2.00')

        # Base printing cost
        base_printing_cost = (rate_per_side * Decimal(str(total_sides_all_copies))).quantize(Decimal('0.01'))

        # Paper Quality surcharge (e.g. 100 GSM)
        paper_quality_cost = Decimal('0.00')
        if paper_quality == '100_GSM':
            gsm_rate = AdditionalServicePricing.get_price('PAPER_100_GSM', Decimal('1.00'))
            paper_quality_cost = (gsm_rate * Decimal(str(total_sheets_all_copies))).quantize(Decimal('0.01'))

        # Binding cost
        binding_cost = Decimal('0.00')
        if binding == 'SPIRAL':
            spiral_rate = AdditionalServicePricing.get_price('BINDING_SPIRAL', Decimal('40.00'))
            binding_cost = (spiral_rate * Decimal(str(copies))).quantize(Decimal('0.01'))
        elif binding == 'STAPLE':
            staple_rate = AdditionalServicePricing.get_price('BINDING_STAPLE', Decimal('5.00'))
            binding_cost = (staple_rate * Decimal(str(copies))).quantize(Decimal('0.01'))

        # Lamination cost (₹20 per document copy or sheet)
        lamination_cost = Decimal('0.00')
        if lamination:
            lam_rate = AdditionalServicePricing.get_price('LAMINATION', Decimal('20.00'))
            lamination_cost = (lam_rate * Decimal(str(copies))).quantize(Decimal('0.01'))

        # Urgent Surcharge (flat fee)
        urgent_cost = Decimal('0.00')
        if is_urgent:
            urgent_cost = AdditionalServicePricing.get_price('URGENT_SURCHARGE', Decimal('20.00'))

        # Subtotal
        subtotal = (
            base_printing_cost +
            paper_quality_cost +
            binding_cost +
            lamination_cost +
            urgent_cost
        ).quantize(Decimal('0.01'))

        # Tax calculation
        try:
            shop_settings = ShopSettings.get_settings()
            tax_percentage = shop_settings.tax_percentage
        except Exception:
            tax_percentage = Decimal('0.00')

        if tax_percentage > 0:
            tax_amount = (subtotal * (tax_percentage / Decimal('100.00'))).quantize(Decimal('0.01'))
        else:
            tax_amount = Decimal('0.00')

        # Discount
        discount_amount = Decimal(str(discount_amount)).quantize(Decimal('0.01'))

        # Total Price
        total_price = max(Decimal('0.00'), (subtotal + tax_amount - discount_amount)).quantize(Decimal('0.01'))

        return {
            'selected_pages_count': selected_pages_count,
            'sides_per_copy': sides_per_copy,
            'sheets_per_copy': sheets_per_copy,
            'total_sides_all_copies': total_sides_all_copies,
            'total_sheets_all_copies': total_sheets_all_copies,
            'rate_per_side': rate_per_side,
            'base_printing_cost': base_printing_cost,
            'paper_quality_cost': paper_quality_cost,
            'binding_cost': binding_cost,
            'lamination_cost': lamination_cost,
            'urgent_cost': urgent_cost,
            'subtotal': subtotal,
            'tax_percentage': tax_percentage,
            'tax_amount': tax_amount,
            'discount_amount': discount_amount,
            'total_price': total_price,
        }
