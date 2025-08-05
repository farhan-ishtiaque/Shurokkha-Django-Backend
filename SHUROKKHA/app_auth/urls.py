from django.urls import path
from .views import register_user, login_user, user_profile, update_user_info, set_home_address, get_home_address 
from .views import get_emergency_info, update_emergency_info, test_registration_data
urlpatterns = [
    path('register/', register_user, name='register_user'),
    path('test-register/', test_registration_data, name='test_registration_data'),
    path('login/', login_user, name='login_user'),
    path('profile/', user_profile),
    path('update_info/', update_user_info),
    path('get-home-address/', get_home_address),
    path('set-home-address/', set_home_address),
    path('get-emergency-info/', get_emergency_info),
    path('update-emergency-info/', update_emergency_info),
]
