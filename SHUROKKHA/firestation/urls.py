from django.urls import path
from django.shortcuts import render
from django.http import JsonResponse
from . import views

app_name = 'fire'

urlpatterns = [
   
path('login/', views.fire_login_view, name='fire_login'),
    path('dashboard/', views.firestation_dashboard, name='fire_dashboard'),
     path('update-status/', views.update_status, name='update_status'),
    path('change-password/', views.fire_change_password, name='fire_change_password'),
    path('fire-stations/delete/<int:station_id>/', views.delete_fire_station, name='delete_fire_station'),
    path('user-info/<int:user_id>/', views.view_user_info, name='view_user_info'),
     path('logout/', views.fire_logout_view, name='fire_logout'),
     path('api/latest-reports/', views.get_latest_reports_api, name='latest_reports_api'),
     path('api/user-info/<int:user_id>/', views.get_user_info_api, name='user_info_api'),
     path('api/available-firemen/', views.get_available_firemen_api, name='available_firemen_api'),
     path('api/test-simple/', lambda request: JsonResponse({'test': 'works'}), name='test_simple_api'),
     path('api/assign-fireman/', views.assign_fireman_to_report, name='assign_fireman_api'),
     path('api/assign-nearest-station/', views.assign_nearest_station, name='assign_nearest_station_api'),

     path('test-api/', lambda request: render(request, 'fire/test_api.html'), name='test_api'),
     
     # Fireman management URLs
     path('manage-firemen/', views.manage_firemen, name='manage_firemen'),
     path('api/add-fireman/', views.add_fireman, name='add_fireman'),
     path('api/update-fireman/<int:fireman_id>/', views.update_fireman, name='update_fireman'),
     path('api/delete-fireman/<int:fireman_id>/', views.delete_fireman, name='delete_fireman'),
]