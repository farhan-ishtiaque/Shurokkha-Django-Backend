from django.contrib import admin
from .models import FireStation, Location

# Register your models here.

@admin.register(FireStation)
class FireStationAdmin(admin.ModelAdmin):
    list_display = ['station_id', 'name', 'postal_code']
    search_fields = ['name', 'station_id', 'postal_code']

@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ['latitude', 'longitude']
