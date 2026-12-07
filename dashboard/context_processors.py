"""
Context processor to make shop settings available to all templates.
"""
from django.conf import settings

def shop_context(request):
    try:
        from dashboard.models import ShopSettings
        shop_settings = ShopSettings.get_settings()
    except Exception:
        shop_settings = None

    return {
        'shop_settings': shop_settings,
        'CURRENCY_SYMBOL': getattr(settings, 'CURRENCY_SYMBOL', '₹'),
        'CURRENCY_CODE': getattr(settings, 'CURRENCY_CODE', 'INR'),
        'SHOP_NAME': getattr(settings, 'SHOP_NAME', 'Smart Xerox Center'),
        'SHOP_OWNER': getattr(settings, 'SHOP_OWNER', 'Rahul Patel'),
    }
