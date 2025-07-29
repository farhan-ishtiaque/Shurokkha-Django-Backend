from django.db import models
class Location(models.Model):
    address = models.CharField(max_length=100)
    latitude = models.FloatField()
    longitude = models.FloatField()

    def __str__(self):
        return f"{self.area}, {self.city} ({self.latitude}, {self.longitude})"
class FireStation(models.Model):
    station_id = models.CharField(max_length=4, primary_key=True)
    name = models.CharField(max_length=100)
    password = models.CharField(max_length=128)
    postal_code = models.CharField(max_length=10)
    location = models.ForeignKey(Location, null=True,blank=True,on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.name} ({self.postal_code})"

