from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    path('checkout/<uuid:order_token>/', views.checkout_view, name='checkout'),
    path('verify-razorpay/', views.verify_razorpay_payment, name='verify_razorpay'),
    path('submit-upi/<uuid:order_token>/', views.submit_manual_upi, name='submit_upi'),
    path('select-cash/<uuid:order_token>/', views.select_cash_payment, name='select_cash'),
    path('simulate-test/<uuid:order_token>/', views.simulate_test_payment, name='simulate_test'),
]
