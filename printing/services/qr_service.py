import os
import qrcode
from django.conf import settings
from dashboard.models import ShopSettings


class QRCodeService:
    @classmethod
    def generate_shop_qr(cls, target_url=None):
        """
        Generates and saves the shop QR code image for customer scanning.
        Points to configured public shop URL or portal.
        """
        shop_settings = ShopSettings.get_settings()
        if not target_url:
            base_url = shop_settings.public_shop_url.rstrip('/')
            target_url = f"{base_url}/portal/"

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=12,
            border=4,
        )
        qr.add_data(target_url)
        qr.make(fit=True)

        # Generate styled QR code with deep purple / blue brand tint
        img = qr.make_image(fill_color="#2b1055", back_color="#ffffff")

        output_dir = os.path.join(settings.MEDIA_ROOT, 'shop_qr')
        os.makedirs(output_dir, exist_ok=True)
        filename = 'smart_xerox_shop_qr.png'
        file_path = os.path.join(output_dir, filename)
        img.save(file_path)

        # Update shop settings relative path
        relative_path = f"shop_qr/{filename}"
        shop_settings.qr_code_image = relative_path
        shop_settings.save(update_fields=['qr_code_image'])

        return {
            'target_url': target_url,
            'file_path': file_path,
            'relative_path': relative_path,
            'url': f"{settings.MEDIA_URL}{relative_path}"
        }

    @classmethod
    def generate_order_tracking_qr(cls, order_token):
        """
        Generates a small tracking QR code for embedding on invoices.
        """
        shop_settings = ShopSettings.get_settings()
        base_url = shop_settings.public_shop_url.rstrip('/')
        tracking_url = f"{base_url}/track/{order_token}/"

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        qr.add_data(tracking_url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#1e1e2d", back_color="#ffffff")

        output_dir = os.path.join(settings.MEDIA_ROOT, 'order_qrs')
        os.makedirs(output_dir, exist_ok=True)
        file_path = os.path.join(output_dir, f"{order_token}.png")
        img.save(file_path)
        return file_path
