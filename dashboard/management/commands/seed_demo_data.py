from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from accounts.models import UserProfile, UserRole
from customers.models import Customer
from printing.models import (
    PaperSize, PrintPricing, AdditionalServicePricing,
    Printer, ColorMode, PrintSide
)
from dashboard.models import ShopSettings


class Command(BaseCommand):
    help = 'Seeds initial demo data for Smart Xerox Center'

    def handle(self, *args, **options):
        self.stdout.write("Seeding Smart Xerox Center demo data...")

        # 1. Shop Settings
        settings = ShopSettings.get_settings()
        settings.shop_name = 'Smart Xerox Center'
        settings.owner_name = 'Urvish Patel'
        settings.shop_phone = '+91 90815 01613'
        settings.shop_email = 'urvish@smartxerox.in'
        settings.address_line = 'Shop No. 12, Sahjanand Complex, C.G. Road'
        settings.city = 'Ahmedabad'
        settings.state = 'Gujarat'
        settings.pincode = '380009'
        settings.upi_id = 'urvishpatel008@okaxis'
        settings.upi_name = 'Smart Xerox Center'
        settings.public_shop_url = 'http://127.0.0.1:8000'
        settings.tax_percentage = Decimal('0.00')
        settings.save()
        self.stdout.write(self.style.SUCCESS("[OK] Shop settings initialized"))

        # 2. Paper Sizes
        a4, _ = PaperSize.objects.get_or_create(name='A4', defaults={'description': 'Standard 210 x 297 mm', 'sort_order': 1})
        a3, _ = PaperSize.objects.get_or_create(name='A3', defaults={'description': 'Large 297 x 420 mm', 'sort_order': 2})
        legal, _ = PaperSize.objects.get_or_create(name='Legal', defaults={'description': 'Legal 216 x 356 mm', 'sort_order': 3})
        self.stdout.write(self.style.SUCCESS("[OK] Paper sizes created"))

        # 3. Print Pricing (Exact demo rates from specifications)
        # A4 B&W Single: ₹2/page
        # A4 B&W Double: ₹1.50/printed side
        # A4 Colour: ₹10/page
        # A3 B&W: ₹5/page
        # A3 Colour: ₹20/page
        pricing_data = [
            (a4, ColorMode.BW, PrintSide.SINGLE, Decimal('2.00')),
            (a4, ColorMode.BW, PrintSide.DOUBLE, Decimal('1.50')),
            (a4, ColorMode.COLOUR, PrintSide.SINGLE, Decimal('10.00')),
            (a4, ColorMode.COLOUR, PrintSide.DOUBLE, Decimal('10.00')),
            (a3, ColorMode.BW, PrintSide.SINGLE, Decimal('5.00')),
            (a3, ColorMode.BW, PrintSide.DOUBLE, Decimal('4.50')),
            (a3, ColorMode.COLOUR, PrintSide.SINGLE, Decimal('20.00')),
            (a3, ColorMode.COLOUR, PrintSide.DOUBLE, Decimal('20.00')),
            (legal, ColorMode.BW, PrintSide.SINGLE, Decimal('3.00')),
            (legal, ColorMode.BW, PrintSide.DOUBLE, Decimal('2.50')),
            (legal, ColorMode.COLOUR, PrintSide.SINGLE, Decimal('12.00')),
            (legal, ColorMode.COLOUR, PrintSide.DOUBLE, Decimal('12.00')),
        ]
        for size, color, side, rate in pricing_data:
            PrintPricing.objects.update_or_create(
                paper_size=size,
                color_mode=color,
                print_side=side,
                defaults={'price_per_side': rate, 'is_active': True}
            )
        self.stdout.write(self.style.SUCCESS("[OK] Print pricing configured"))

        # 4. Additional Services
        # Lamination: ₹20, Spiral Binding: ₹40, Urgent: ₹20 extra
        services = [
            ('BINDING_SPIRAL', 'Spiral Binding', Decimal('40.00')),
            ('BINDING_STAPLE', 'Corner Stapling', Decimal('5.00')),
            ('LAMINATION', 'Document Lamination', Decimal('20.00')),
            ('URGENT_SURCHARGE', 'Urgent Printing Priority Surcharge', Decimal('20.00')),
            ('PAPER_100_GSM', 'Premium Bond Paper (100 GSM) Surcharge', Decimal('1.00')),
        ]
        for code, name, price in services:
            AdditionalServicePricing.objects.update_or_create(
                service_code=code,
                defaults={'name': name, 'price': price, 'is_active': True}
            )
        self.stdout.write(self.style.SUCCESS("[OK] Additional service rates configured"))

        # 5. Default Printer (HP LaserJet Pro)
        printer, _ = Printer.objects.get_or_create(
            name='HP LaserJet Pro',
            defaults={
                'model_name': 'HP LaserJet Pro M404dn',
                'connection_type': 'SPOOLER',
                'spooler_name': 'HP LaserJet Pro M404dn',
                'status': 'ONLINE',
                'is_default': True,
                'is_active': True,
            }
        )
        printer.supported_sizes.set([a4, a3, legal])
        self.stdout.write(self.style.SUCCESS("[OK] Default printer initialized"))

        # 6. User Roles and Accounts
        # Super Admin / Owner: admin / admin123
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'urvish@smartxerox.in',
                'first_name': 'Urvish',
                'last_name': 'Patel',
                'is_staff': True,
                'is_superuser': True,
            }
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()
        admin_profile, _ = UserProfile.objects.get_or_create(user=admin_user)
        admin_profile.role = UserRole.SUPER_ADMIN
        admin_profile.phone = '+91 90815 01613'
        admin_profile.save()

        # Staff: staff / staff123
        staff_user, created = User.objects.get_or_create(
            username='staff',
            defaults={
                'email': 'staff@smartxerox.in',
                'first_name': 'Amit',
                'last_name': 'Sharma',
                'is_staff': True,
            }
        )
        if created:
            staff_user.set_password('staff123')
            staff_user.save()
        staff_profile, _ = UserProfile.objects.get_or_create(user=staff_user)
        staff_profile.role = UserRole.STAFF
        staff_profile.phone = '+91 98765 43211'
        staff_profile.save()

        # Customer: customer / customer123
        cust_user, created = User.objects.get_or_create(
            username='customer',
            defaults={
                'email': 'smit.patel@example.com',
                'first_name': 'Smit',
                'last_name': 'Patel',
            }
        )
        if created:
            cust_user.set_password('customer123')
            cust_user.save()
        cust_profile, _ = UserProfile.objects.get_or_create(user=cust_user)
        cust_profile.role = UserRole.CUSTOMER
        cust_profile.phone = '+91 98250 12345'
        cust_profile.save()

        # Customer record
        Customer.objects.get_or_create(
            user=cust_user,
            defaults={
                'full_name': 'Smit Patel',
                'phone': '+91 98250 12345',
                'email': 'smit.patel@example.com',
                'address': 'Satellite, Ahmedabad',
                'is_registered': True,
            }
        )
        self.stdout.write(self.style.SUCCESS("[OK] User accounts (admin, staff, customer) created"))
        self.stdout.write(self.style.SUCCESS("All demo data seeded successfully!"))
