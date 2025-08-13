from django.urls import path
from . import views

urlpatterns = [
    # Auth & Dashboard
    path('login/', views.police_login_view, name='police_login'),
    path('dashboard/', views.police_dashboard, name='police_dashboard'),
    path('change-password/', views.police_change_password, name='police_change_password'),

    # Officer Management
    path('register-officer/', views.register_officer, name='register_officer'),

    path('get-available-officers/', views.get_available_officers, name='get_available_officers'),
    path('assign-officer/', views.assign_officer, name='assign_officer'),

    # Report Status Update
    path('update-status/', views.update_police_status, name='update_police_status'),

    # User Info (HTML view + API)
    path('user-info/<int:user_id>/', views.police_view_user_info, name='police_view_user_info'),
    path('api/user-info/<int:user_id>/', views.police_user_info_api, name='police_user_info_api'),
]
