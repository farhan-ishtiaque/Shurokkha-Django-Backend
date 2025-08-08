from django.conf import settings
from django.utils import timezone
from django.db import models

class PoliceOfficer(models.Model):
    station = models.ForeignKey('PoliceStation', on_delete=models.CASCADE, related_name='officers')
    unit_id = models.CharField(max_length=20)
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    username = models.CharField(max_length=50, unique=True)
    password = models.CharField(max_length=128)
    phone_number = models.CharField(max_length=20)
    nid_number = models.CharField(max_length=30)
    dob = models.DateField(null=True, blank=True)
    license_number = models.CharField(max_length=50)
    license_validity = models.DateField(null=True, blank=True)
    address = models.CharField(max_length=255)
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.unit_id})"
from django.db import models

class PoliceStation(models.Model):
    station_id = models.CharField(max_length=4, primary_key=True)
    name = models.CharField(max_length=100)
    password = models.CharField(max_length=128)
    postal_code = models.CharField(max_length=10)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f"{self.name} ({self.postal_code})"

