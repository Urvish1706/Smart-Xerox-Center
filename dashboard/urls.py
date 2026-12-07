from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.admin_dashboard, name='index'),
    path('api/charts/', views.api_chart_data, name='api_charts'),
    path('orders/', views.order_list, name='orders'),
    path('orders/<str:order_id>/', views.order_detail, name='order_detail'),
    path('queue/', views.print_queue, name='print_queue'),
    path('payment/verify/<int:payment_id>/', views.verify_payment_action, name='verify_payment'),
    path('printers/', views.printers_view, name='printers'),
    path('customers/', views.customers_view, name='customers'),
    path('pricing/', views.pricing_view, name='pricing'),
    path('settings/', views.shop_settings_view, name='settings'),
    path('settings/cleanup-files/', views.cleanup_files_view, name='cleanup_files'),
    path('shop-qr/', views.shop_qr_view, name='shop_qr'),
    path('reports/', views.reports_view, name='reports'),
]
