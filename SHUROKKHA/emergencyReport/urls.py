from django.urls import path
from . import views

urlpatterns = [
    path('submit-fire-report/', views.create_fire_report),
]
