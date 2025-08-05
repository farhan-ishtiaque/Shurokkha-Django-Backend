from django.urls import path
from . import views

urlpatterns = [
   
path('login/', views.hospital_login_view, name='medical_login'),
    path('dashboard/', views.hospital_dashboard, name='medical_dashboard'),
     path('update-status/', views.update_status, name='update_status'),
    path('change-password/', views.hospital_change_password, name='medical_change_password'),
    path('hospital/delete/<int:hospital_id>/', views.delete_hospital, name='delete_medical'),
    path('user-info/<int:user_id>/', views.view_user_info, name='view_user_info'),
    path('register-driver/', views.register_driver, name='hospital_register_driver'),
    path('assign-report/<int:report_id>/', views.assign_medical_report, name='assign_medical_report'),
     path('logout/', views.hospital_logout_view, name='medical_logout'),
     path('get_driver_locations/', views.get_driver_locations, name='get_driver_locations'),
]