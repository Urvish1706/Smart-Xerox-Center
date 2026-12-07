from django.urls import path
from . import views

app_name = 'customers'

urlpatterns = [
    path('dashboard/', views.customer_dashboard, name='dashboard'),
    path('track/<uuid:order_token>/', views.track_order, name='track_order'),
    path('api/order-status/<uuid:order_token>/', views.api_order_status, name='api_order_status'),
    path('invoice/<uuid:order_token>/', views.download_invoice, name='download_invoice'),
]
