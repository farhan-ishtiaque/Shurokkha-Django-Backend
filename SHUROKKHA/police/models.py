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

