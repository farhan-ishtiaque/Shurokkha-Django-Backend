from django.urls import path,include
from django.contrib.auth import views as auth_views
from . import views
from django.contrib.auth.views import LogoutView
from rest_framework.routers import DefaultRouter
from .views import add_police_station,police_station_list,TaskViewSet,fire_station_list,add_fire_station,verify_police_report_ml
router = DefaultRouter() #registering default api routes from view set
router.register(r'tasks', TaskViewSet)
from rest_framework_simplejwt.views import (
     TokenObtainPairView,
     TokenRefreshView,
)

urlpatterns = [
path('api/verify-police-report-ml/', verify_police_report_ml, name='verify_police_report_ml'),
    path('add-fire-station/', views.add_fire_station, name='add_fire_station'),
    path('fire-stations/', views.fire_station_list, name='fire_station_list'),
    path('police-stations/', views.police_station_list, name='police_station_list'),
    path('add-police-station/', views.add_police_station, name='add_police_station'),
    path('change-password/', views.change_password, name='change_password'),
    path('live-map/', views.live_map_view, name='live_map'),
    path('api/token/', TokenObtainPairView.as_view(),
        name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(),
        name='token_refresh'), #refreshes access token
    path('api/', include(router.urls)),
    path('admin_dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('operator_dashboard/', views.operator_dashboard, name='operator_dashboard'),
    path('operator/mark-assigned/', views.mark_report_assigned, name='mark_report_assigned'),
    path('operator/mark-assigned2/', views.mark_report_assigned2, name='mark_report_assigned2'),
    path('operator/mark-station-assigned/', views.mark_station_assigned, name='mark_station_assigned'),
    path('operator/assign-nearest-medical-driver/', views.assign_nearest_medical_driver, name='assign_nearest_medical_driver'),
    path('operator/get-available-drivers/', views.get_available_drivers, name='get_available_drivers'),
    path('operator/assign-driver/', views.assign_driver_to_report, name='assign_driver_to_report'),
    path('operators/', views.operator_list, name='operator_list'),
    path('operators/add/', views.add_operator, name='add_operator'),
    path('operators/edit/<int:user_id>/', views.edit_operator, name='edit_operator'),
    path('operators/delete/<int:user_id>/', views.delete_operator, name='delete_operator'),
    path('operators/set_password/<int:user_id>/', views.set_password, name='set_operator_password'),
    path('search/', views.search_list, name='search_list'),
    path('register-hospital/', views.register_hospital, name='register_hospital'),
    path('hospital-list/', views.hospital_list, name='hospital_list'),
    path('logout/', LogoutView.as_view(next_page='login'), name='logout'),
    path('verify-fire-report/', views.verify_fire_report, name='verify_fire_report'),
    path('operator/assign-medical/<int:report_id>/', views.assign_medical_report, name='assign_medical_report'),
    path('operator/assign-fire/<int:report_id>/', views.assign_fire_report, name='assign_fire_report'),
    path('api/user-info/<int:user_id>/', views.operator_user_info_api, name='operator_user_info_api'),

  
]
