from django.db import models
from django.contrib.auth.hashers import make_password

class Location(models.Model):
    latitude = models.FloatField()
    longitude = models.FloatField()

    def __str__(self):
        return f"({self.latitude}, {self.longitude})"

class FireStation(models.Model):
    station_id = models.CharField(max_length=4, primary_key=True)
    name = models.CharField(max_length=100)
    password = models.CharField(max_length=128)
    postal_code = models.CharField(max_length=10)
    location = models.ForeignKey(Location, null=True,blank=True,on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.name} ({self.postal_code})"

