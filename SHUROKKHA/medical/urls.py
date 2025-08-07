from django.urls import path
from . import views

urlpatterns = [
   
path('login/', views.hospital_login_view, name='medical_login'),
    path('dashboard/', views.hospital_dashboard, name='medical_dashboard'),
     path('update-status/', views.update_status, name='update_status'),
    path('change-password/', views.hospital_change_password, name='medical_change_password'),
    path('hospital/delete/<int:hospital_id>/', views.delete_hospital, name='delete_medical'),
    path('user-info/<int:user_id>/', views.view_user_info, name='view_user_info'),
    path('register-driver/', views.register_driver, name='register_driver'),
     path('user-info/<int:user_id>/', views.view_user_info, name='view_user_info'),
     path('logout/', views.hospital_logout_view, name='medical_logout'),
      path("api/user-info/<int:user_id>/", views.medical_user_info_api, name="medical_user_info_api"),
path("api/assign-driver/", views.assign_driver, name="assign_driver_api"),
path("api/drivers-by-distance/<int:report_id>/", views.get_sorted_drivers_by_distance, name="drivers_by_distance"),

]