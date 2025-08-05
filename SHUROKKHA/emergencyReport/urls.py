from django.urls import path
from . import views

urlpatterns = [
    path('submit-fire-report/', views.create_fire_report),
    path('submit-medical-report/', views.create_medical_report),
    path('submit-police-report/', views.create_police_report),
]
