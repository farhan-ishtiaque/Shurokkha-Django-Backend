from django.urls import path
from . import views

urlpatterns = [
    path('submit-fire-report/', views.create_fire_report),
    path('submit-medical-report/', views.create_medical_report),
    path('submit-police-report/', views.create_police_report),

    path('update-operator-status/', views.update_operator_status, name='update_operator_status'),

]
