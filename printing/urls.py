from django.urls import path
from . import views

app_name = 'printing'

urlpatterns = [
    # Customer Portal
    path('portal/', views.customer_portal, name='portal'),
    path('order/submit/', views.submit_order, name='submit_order'),

    # AJAX APIs
    path('api/detect-document/', views.api_detect_document, name='api_detect_document'),
    path('api/calculate-price/', views.api_calculate_price, name='api_calculate_price'),

    # Document secure download
    path('document/<uuid:order_token>/<int:file_id>/', views.secure_file_download, name='secure_file_download'),

    # Local Print Agent REST APIs
    path('api/agent/poll-job/', views.agent_poll_job, name='agent_poll_job'),
    path('api/agent/update-job/', views.agent_update_job, name='agent_update_job'),
    path('api/agent/heartbeat/', views.agent_heartbeat, name='agent_heartbeat'),
]
