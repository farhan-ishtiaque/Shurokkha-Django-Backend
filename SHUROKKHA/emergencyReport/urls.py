from django.urls import path
from . import views
from .views import submit_fire_report

urlpatterns = [
    path('api/fire-report/', views.create_fire_report),
    path('submit-fire-report/', submit_fire_report, name='submit_fire_report'),
]
