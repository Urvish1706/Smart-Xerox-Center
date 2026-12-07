import os
import io
import json
from decimal import Decimal
from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile

from accounts.models import UserProfile, UserRole
from customers.models import Customer
from printing.models import (
    PaperSize, PrintPricing, AdditionalServicePricing,
    Printer, PrintOrder, PrintOrderFile, PrintJob,
    OrderStatus, PaymentStatus, ColorMode, PrintSide
)
from payments.models import Payment, PaymentMethod
from dashboard.models import ShopSettings
from printing.services.pdf_service import DocumentProcessingService
from printing.services.pricing_service import PriceCalculationService
from printing.services.qr_service import QRCodeService
from dashboard.services.invoice_service import InvoiceGenerator
from dashboard.services.report_service import AnalyticsReportService
from payments.services.razorpay_service import RazorpayService


class SmartXeroxTests(TestCase):
    def setUp(self):
        # 1. Shop Settings
        self.shop_settings = ShopSettings.get_settings()
        self.shop_settings.shop_name = 'Smart Xerox Center'
        self.shop_settings.owner_name = 'Urvish Patel'
        self.shop_settings.city = 'Ahmedabad'
        self.shop_settings.public_shop_url = 'http://127.0.0.1:8000'
        self.shop_settings.tax_percentage = Decimal('0.00')
        self.shop_settings.save()

        # 2. Paper sizes
        self.a4 = PaperSize.objects.create(name='A4', sort_order=1)
        self.a3 = PaperSize.objects.create(name='A3', sort_order=2)

        # 3. Demo pricing matrix
        # A4 B&W Single: ₹2.00
        # A4 B&W Double: ₹1.50/printed side
        # A4 Colour: ₹10.00
        # A3 B&W: ₹5.00
        # A3 Colour: ₹20.00
        PrintPricing.objects.create(paper_size=self.a4, color_mode=ColorMode.BW, print_side=PrintSide.SINGLE, price_per_side=Decimal('2.00'))
        PrintPricing.objects.create(paper_size=self.a4, color_mode=ColorMode.BW, print_side=PrintSide.DOUBLE, price_per_side=Decimal('1.50'))
        PrintPricing.objects.create(paper_size=self.a4, color_mode=ColorMode.COLOUR, print_side=PrintSide.SINGLE, price_per_side=Decimal('10.00'))
        PrintPricing.objects.create(paper_size=self.a4, color_mode=ColorMode.COLOUR, print_side=PrintSide.DOUBLE, price_per_side=Decimal('10.00'))
        PrintPricing.objects.create(paper_size=self.a3, color_mode=ColorMode.BW, print_side=PrintSide.SINGLE, price_per_side=Decimal('5.00'))
        PrintPricing.objects.create(paper_size=self.a3, color_mode=ColorMode.COLOUR, print_side=PrintSide.SINGLE, price_per_side=Decimal('20.00'))

        # 4. Finishing rates: Spiral Binding: ₹40, Lamination: ₹20, Urgent: ₹20
        AdditionalServicePricing.objects.create(service_code='BINDING_SPIRAL', name='Spiral Binding', price=Decimal('40.00'))
        AdditionalServicePricing.objects.create(service_code='BINDING_STAPLE', name='Corner Stapling', price=Decimal('5.00'))
        AdditionalServicePricing.objects.create(service_code='LAMINATION', name='Lamination', price=Decimal('20.00'))
        AdditionalServicePricing.objects.create(service_code='URGENT_SURCHARGE', name='Urgent Surcharge', price=Decimal('20.00'))

        # 5. Default Printer
        self.printer = Printer.objects.create(
            name='HP LaserJet Pro',
            model_name='HP LaserJet Pro M404dn',
            connection_type='MOCK',
            is_default=True,
            status='ONLINE'
        )

        # 6. Users
        self.admin_user = User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
        admin_prof, _ = UserProfile.objects.get_or_create(user=self.admin_user)
        admin_prof.role = UserRole.SUPER_ADMIN
        admin_prof.save()

        self.staff_user = User.objects.create_user('staff', 'staff@example.com', 'staff123')
        staff_prof, _ = UserProfile.objects.get_or_create(user=self.staff_user)
        staff_prof.role = UserRole.STAFF
        staff_prof.save()

        self.cust_user = User.objects.create_user('customer', 'cust@example.com', 'cust123')
        cust_prof, _ = UserProfile.objects.get_or_create(user=self.cust_user)
        cust_prof.role = UserRole.CUSTOMER
        cust_prof.save()

        self.customer = Customer.objects.create(
            user=self.cust_user,
            full_name='Smit Patel',
            phone='9825012345',
            email='smit@example.com',
            is_registered=True
        )

        self.client = Client()

    def test_pricing_calculation_single_sided(self):
        """
        Tests A4 B&W Single Side: 10 pages, 1 copy = 10 * ₹2 = ₹20.00
        """
        breakdown = PriceCalculationService.calculate_order_price(
            paper_size_id=self.a4.id,
            color_mode=ColorMode.BW,
            print_side=PrintSide.SINGLE,
            total_pages=10,
            copies=1
        )
        self.assertEqual(breakdown['selected_pages_count'], 10)
        self.assertEqual(breakdown['total_sides_all_copies'], 10)
        self.assertEqual(breakdown['rate_per_side'], Decimal('2.00'))
        self.assertEqual(breakdown['base_printing_cost'], Decimal('20.00'))
        self.assertEqual(breakdown['total_price'], Decimal('20.00'))

    def test_pricing_calculation_duplex_with_finishing(self):
        """
        Tests A4 B&W Double Sided: 10 pages, 2 copies, Spiral Binding (₹40/copy), Urgent (₹20 flat).
        Duplex side rate = ₹1.50 per printed side.
        Sides per copy = 10. Total sides for 2 copies = 20 sides.
        Base cost = 20 * 1.50 = ₹30.00.
        Binding = 2 * 40 = ₹80.00.
        Urgent = ₹20.00.
        Grand Total = 30 + 80 + 20 = ₹130.00.
        """
        breakdown = PriceCalculationService.calculate_order_price(
            paper_size_id=self.a4.id,
            color_mode=ColorMode.BW,
            print_side=PrintSide.DOUBLE,
            total_pages=10,
            copies=2,
            binding='SPIRAL',
            is_urgent=True
        )
        self.assertEqual(breakdown['total_sides_all_copies'], 20)
        self.assertEqual(breakdown['sheets_per_copy'], 5)  # 10 pages / 2 = 5 physical sheets
        self.assertEqual(breakdown['rate_per_side'], Decimal('1.50'))
        self.assertEqual(breakdown['base_printing_cost'], Decimal('30.00'))
        self.assertEqual(breakdown['binding_cost'], Decimal('80.00'))
        self.assertEqual(breakdown['urgent_cost'], Decimal('20.00'))
        self.assertEqual(breakdown['total_price'], Decimal('130.00'))

    def test_custom_page_range_parsing(self):
        """
        Tests parsing '1-3, 5, 8-10' out of 10 pages -> 1, 2, 3, 5, 8, 9, 10 (7 pages).
        """
        pages = DocumentProcessingService.parse_page_range('1-3, 5, 8-10', 10)
        self.assertEqual(pages, [1, 2, 3, 5, 8, 9, 10])
        self.assertEqual(len(pages), 7)

    def test_pdf_page_detection_with_real_pdf(self):
        """
        Creates an in-memory 3-page PDF with pymupdf and tests page detection.
        """
        import pymupdf as fitz
        doc = fitz.open()
        doc.new_page()
        doc.new_page()
        doc.new_page()
        pdf_bytes = doc.tobytes()
        doc.close()

        temp_pdf_path = os.path.join(self.shop_settings.city, 'test_sample.pdf')
        # Use simple temp path
        temp_file = 'test_sample_3pages.pdf'
        with open(temp_file, 'wb') as f:
            f.write(pdf_bytes)

        try:
            detected = DocumentProcessingService.get_pdf_page_count(temp_file)
            self.assertEqual(detected, 3)
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)

    def test_order_creation_and_tracking(self):
        """
        Tests placing a print order, generating order token, and accessing tracking view.
        """
        order = PrintOrder.objects.create(
            order_id=PrintOrder.generate_order_id(),
            customer=self.customer,
            paper_size=self.a4,
            color_mode=ColorMode.BW,
            print_side=PrintSide.SINGLE,
            copies=1,
            base_pages_count=5,
            total_sides_printed=5,
            sheets_used=5,
            rate_per_side=Decimal('2.00'),
            subtotal=Decimal('10.00'),
            total_price=Decimal('10.00'),
            assigned_printer=self.printer
        )
        self.assertTrue(order.order_id.startswith('SXC-'))
        self.assertIsNotNone(order.order_token)

        # Access tracking endpoint
        response = self.client.get(reverse('customers:track_order', kwargs={'order_token': order.order_token}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, order.order_id)

    def test_payment_signature_verification_and_state_change(self):
        """
        Tests payment verification and order state transition to PAID / QUEUED.
        """
        order = PrintOrder.objects.create(
            order_id=PrintOrder.generate_order_id(),
            customer=self.customer,
            paper_size=self.a4,
            total_price=Decimal('50.00'),
            assigned_printer=self.printer
        )
        payment = Payment.objects.create(
            order=order,
            transaction_id='TXN-TEST-12345',
            payment_method=PaymentMethod.RAZORPAY,
            amount=Decimal('50.00')
        )
        payment.mark_as_verified()

        order.refresh_from_db()
        self.assertEqual(order.payment_status, PaymentStatus.PAID)
        self.assertEqual(order.status, OrderStatus.PAID)

    def test_invoice_generation(self):
        """
        Tests ReportLab PDF invoice generation. Verifies binary output starts with %PDF-.
        """
        order = PrintOrder.objects.create(
            order_id=PrintOrder.generate_order_id(),
            customer=self.customer,
            paper_size=self.a4,
            copies=2,
            base_pages_count=4,
            total_sides_printed=8,
            sheets_used=8,
            rate_per_side=Decimal('2.00'),
            subtotal=Decimal('16.00'),
            total_price=Decimal('16.00'),
            assigned_printer=self.printer
        )
        pdf_bytes = InvoiceGenerator.generate_invoice_pdf(order)
        self.assertTrue(pdf_bytes.startswith(b'%PDF-'))

    def test_print_agent_api_authentication(self):
        """
        Tests local print agent API authentication and job polling.
        """
        # Unauthenticated request should fail with 403
        response = self.client.get(reverse('printing:agent_poll_job'))
        self.assertEqual(response.status_code, 403)

        # Authenticated with valid token
        response = self.client.get(
            reverse('printing:agent_poll_job'),
            HTTP_X_PRINT_AGENT_TOKEN=self.shop_settings.print_agent_api_token
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('has_job', data)

    def test_role_based_access_controls(self):
        """
        Tests that non-staff cannot access admin dashboard.
        """
        # Anonymous user gets redirected to login
        response = self.client.get(reverse('dashboard:index'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

        # Customer user gets access denied redirect
        self.client.force_login(self.cust_user)
        response = self.client.get(reverse('dashboard:index'))
        self.assertEqual(response.status_code, 302)
        self.client.logout()

        # Admin user gets 200 OK
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse('dashboard:index'))
        self.assertEqual(response.status_code, 200)

    def test_printer_test_print_action(self):
        """
        Tests sending a test print to a printer via POST /dashboard/printers/
        """
        self.client.force_login(self.admin_user)
        response = self.client.post(reverse('dashboard:printers'), {
            'action': 'test_print',
            'printer_id': self.printer.id
        })
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('dashboard:printers'))

    def test_add_and_remove_printer_action(self):
        """
        Tests creating and removing a printer via POST /dashboard/printers/
        """
        self.client.force_login(self.admin_user)

        # 1. Add printer
        response = self.client.post(reverse('dashboard:printers'), {
            'action': 'create',
            'name': 'Canon ImageRunner 2520',
            'model_name': 'Canon IR 2520',
            'connection_type': 'NETWORK',
            'spooler_name': 'Canon IR 2520 Spooler',
            'is_default': 'on'
        })
        self.assertEqual(response.status_code, 302)
        new_printer = Printer.objects.filter(name='Canon ImageRunner 2520').first()
        self.assertIsNotNone(new_printer)
        self.assertTrue(new_printer.is_default)

        # 2. Set default back to original printer
        response = self.client.post(reverse('dashboard:printers'), {
            'action': 'set_default',
            'printer_id': self.printer.id
        })
        self.assertEqual(response.status_code, 302)
        self.printer.refresh_from_db()
        self.assertTrue(self.printer.is_default)

        # 3. Remove the new printer
        response = self.client.post(reverse('dashboard:printers'), {
            'action': 'delete',
            'printer_id': new_printer.id
        })
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Printer.objects.filter(id=new_printer.id, is_active=True).exists())

    def test_multi_file_order_submission(self):
        """
        Feature 3: Verify placing an order with multiple files sums pages and records all files.
        """
        from django.utils import timezone
        file1 = SimpleUploadedFile("doc1.png", b"fake image content 1", content_type="image/png")
        file2 = SimpleUploadedFile("doc2.png", b"fake image content 2", content_type="image/png")

        post_data = {
            'document': [file1, file2],
            'paper_size': self.a4.id,
            'color_mode': 'BW',
            'print_side': 'SINGLE',
            'orientation': 'PORTRAIT',
            'copies': 1,
            'page_range_type': 'ALL',
            'paper_quality': '75_GSM',
            'binding': 'NONE',
            'full_name': 'Multi File Customer',
            'phone': '9898011223',
            'email': 'multifile@example.com'
        }

        response = self.client.post(reverse('printing:submit_order'), post_data)
        self.assertEqual(response.status_code, 302)

        order = PrintOrder.objects.filter(customer__phone='9898011223').first()
        self.assertIsNotNone(order)
        # 2 image files = 1 page each = 2 base pages
        self.assertEqual(order.base_pages_count, 2)
        self.assertEqual(order.files.count(), 2)
        # Price: 2 pages * ₹2.00 (A4 B&W Single) = ₹4.00
        self.assertEqual(order.total_price, Decimal('4.00'))

    def test_auto_file_privacy_cleanup(self):
        """
        Feature 5: Test that FileCleanupService purges documents of delivered orders past retention days.
        """
        from datetime import timedelta
        from django.utils import timezone
        from dashboard.services.cleanup_service import FileCleanupService

        # Create an order delivered 3 days ago
        order = PrintOrder.objects.create(
            order_id=PrintOrder.generate_order_id(),
            paper_size=self.a4,
            status=OrderStatus.DELIVERED,
            payment_status=PaymentStatus.PAID,
            delivered_at=timezone.now() - timedelta(days=3),
            total_price=Decimal('10.00'),
            base_pages_count=1,
            total_sides_printed=1,
            sheets_used=1,
            rate_per_side=Decimal('2.00')
        )

        test_file = PrintOrderFile.objects.create(
            order=order,
            file='print_documents/test_dummy_cleanup.pdf',
            original_name='confidential_resume.pdf',
            file_type='PDF',
            file_size=1024,
            detected_pages=1,
            is_purged=False
        )

        # Run cleanup
        result = FileCleanupService.cleanup_expired_files(days=2, force=True)
        self.assertTrue(result['success'])
        self.assertGreaterEqual(result['purged_files_count'], 1)

        test_file.refresh_from_db()
        self.assertTrue(test_file.is_purged)
        self.assertIsNotNone(test_file.purged_at)

        # Ensure secure download returns 404 for purged files
        dl_response = self.client.get(
            reverse('printing:secure_file_download', kwargs={'order_token': order.order_token, 'file_id': test_file.id})
        )
        self.assertEqual(dl_response.status_code, 404)
