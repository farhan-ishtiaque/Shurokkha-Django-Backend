from django.urls import path
from django.shortcuts import render
from . import views

urlpatterns = [
   
path('login/', views.fire_login_view, name='fire_login'),
    path('dashboard/', views.firestation_dashboard, name='fire_dashboard'),
     path('update-status/', views.update_status, name='update_status'),
    path('change-password/', views.fire_change_password, name='fire_change_password'),
    path('fire-stations/delete/<int:station_id>/', views.delete_fire_station, name='delete_fire_station'),
    path('user-info/<int:user_id>/', views.view_user_info, name='view_user_info'),
     path('logout/', views.fire_logout_view, name='fire_logout'),
     path('api/latest-reports/', views.get_latest_reports_api, name='latest_reports_api'),
     path('test-api/', lambda request: render(request, 'fire/test_api.html'), name='test_api'),
]