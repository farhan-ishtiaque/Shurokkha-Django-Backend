from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.police_login_view, name='police_login'),
    path('dashboard/', views.police_dashboard, name='police_dashboard'),
    path('change-password/', views.police_change_password, name='police_change_password'),  
     path('user-info/<int:user_id>/', views.police_view_user_info, name='police_view_user_info'),
    path('update-status/', views.update_police_status, name='update_police_status'),
    path('api/user-info/<int:user_id>/', views.police_user_info_api, name='police_user_info_api'),
    path('api/manage-officers/', views.manage_officers_api, name='manage_officers_api'),

]
