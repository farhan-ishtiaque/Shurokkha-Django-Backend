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
     path('user-info/<int:user_id>/', views.view_user_info, name='view_user_info'),
    path('available-drivers/', views.get_available_drivers, name='available_drivers'),
     path('logout/', views.hospital_logout_view, name='medical_logout'),
      path("api/user-info/<int:user_id>/", views.medical_user_info_api, name="medical_user_info_api"),
path("api/assign-driver/", views.assign_driver, name="assign_driver_api"),

]