from django.db import models
from medical.models import Hospital
from firestation.models import FireStation
from police.models import PoliceStation
class eunitDriver(models.Model):
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    username = models.CharField(max_length=100, unique=True)
    password = models.CharField(max_length=100,default='eunit123')
    hospital = models.ForeignKey(Hospital, on_delete=models.CASCADE, null=True, blank=True)
    fire= models.ForeignKey(FireStation, on_delete=models.CASCADE, null=True, blank=True)
    police= models.ForeignKey(PoliceStation, on_delete=models.CASCADE, null=True, blank=True)
    unit_id = models.IntegerField( unique=True)
    address = models.TextField()
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    is_available = models.BooleanField(default=True)
    nid_number = models.CharField(max_length=20, unique=True)
    phone_number = models.CharField(max_length=15, unique=True)

    license_number = models.CharField(max_length=50)
    license_validity = models.DateField()

    dob = models.DateField()

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.username})"
