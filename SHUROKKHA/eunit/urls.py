from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.EunitLoginView.as_view(), name='eunit_login'),
    path('assigned-cases/', views.AssignedCasesView.as_view(), name='assigned_cases'),
    path('update-report-status/', views.UpdateReportStatusView.as_view(), name='update_report_status'),
    path('update-availability/', views.UpdateAvailabilityView.as_view(), name='update_availability'),
    path('test-auth/', views.TestAuthView.as_view(), name='test_auth'),
]
