from django.urls import path
from . import views

urlpatterns = [
   
path('login/', views.fire_login_view, name='fire_login'),
    path('dashboard/', views.firestation_dashboard, name='fire_dashboard'),
     path('update-status/', views.update_status, name='update_status'),
    path('change-password/', views.fire_change_password, name='fire_change_password'),
]