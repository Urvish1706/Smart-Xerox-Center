from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect
import printing.views as printing_views
import customers.views as customer_views

urlpatterns = [
    # Root redirects to login page
    path('', lambda request: redirect('accounts:login'), name='home'),

    # Admin portal
    path('django-admin/', admin.site.urls),

    # App routes
    path('accounts/', include('accounts.urls', namespace='accounts')),
    path('customer/', include('customers.urls', namespace='customers')),
    path('printing/', include('printing.urls', namespace='printing')),
    path('payments/', include('payments.urls', namespace='payments')),
    path('dashboard/', include('dashboard.urls', namespace='dashboard')),

    # Direct short routes for QR and tracking
    path('portal/', printing_views.customer_portal, name='portal'),
    path('track/<uuid:order_token>/', customer_views.track_order, name='direct_track'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
