from django.contrib import admin
from .models import Location, FireReport

@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ['address', 'latitude', 'longitude']
@admin.register(FireReport)
class FireReportAdmin(admin.ModelAdmin):
    list_display = ['id', 'timestamp', 'description']
