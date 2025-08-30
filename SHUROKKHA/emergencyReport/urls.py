from django.urls import path
from . import views

urlpatterns = [
    path('submit-fire-report/', views.create_fire_report),
    path('submit-medical-report/', views.create_medical_report),
    path('submit-police-report/', views.create_police_report),
    
    # New endpoints for Flutter compatibility
    path('report-status/<int:report_id>/', views.get_report_status, name='get_report_status'),
    path('user-reports/', views.get_user_reports, name='get_user_reports'),
    path('update-status/<int:report_id>/', views.update_report_status, name='update_report_status'),

    path('update-operator-status/', views.update_operator_status, name='update_operator_status'),
    
    # Admin endpoints
    path('admin/backfill-hospital-names/', views.backfill_hospital_names, name='backfill_hospital_names'),
]
