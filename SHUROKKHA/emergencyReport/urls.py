from django.urls import path
from . import views

urlpatterns = [
    path('api/fire-report/', views.create_fire_report),
]
