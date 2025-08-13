from django.conf import settings
from django.contrib import admin
from django.urls import path
from django.urls.conf import include
from django.contrib.auth import views as auth_views
from Login import views
from django.conf.urls.static import static  # ✅ REQUIRED


urlpatterns = [
    path('admin/', admin.site.urls),
    path('police/', include(('police.urls', 'police'), namespace='police')),
    path('fire/', include(('firestation.urls', 'fire'), namespace='fire')),  
    path('medical/', include(('medical.urls', 'medical'), namespace='medical')),  

    path('login/', views.custom_login, name='login'),


    # Optional: use built-in logout view or your own

    # Redirect user after login based on role
    path('redirect_user/', views.redirect_user, name='redirect_user'),

    # Include your app's URLs (for dashboard, operator management, etc.)
    path('', include('Login.urls')),


    # Api for Flutter
    path('api/users/', include('app_auth.urls')),

    # Emergency unit (eunit) API for drivers
    path('api/eunit/', include('eunit.urls')),
    
    # Alternative driver endpoint for compatibility
    path('api/driver/', include('eunit.urls')),
    
    # Fallback URL for eunit (for compatibility with existing Flutter apps)
    path('eunit/', include('eunit.urls')),

    # Emergency report API
    path('api/users/emergency/', include('emergencyReport.urls')),
]


if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)