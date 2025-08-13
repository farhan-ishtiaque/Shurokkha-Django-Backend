from django.db import models
from django.conf import settings
from medical.models import Hospital
from firestation.models import FireStation
from eunit.models import eunitDriver
from app_auth.models import AppUser 
from Login.models import User 
from police.models import PoliceStation 
# Status choices for fire report
STATUS_CHOICES = [
    ('accepted', 'Accepted'),
    ('pending', 'Pending'),
    ('completed', 'Completed'),
]

CATEGORY_CHOICES = [
    ('ordinary', 'Ordinary'),
    ('moderate', 'Moderate'),
    ('serious', 'Serious'),
]
  

# Updated Location model with a single address field
class Location(models.Model):
    address = models.TextField(null=True,blank=True)  # Full address as one column
    latitude = models.FloatField()
    longitude = models.FloatField()

    def __str__(self):
        return f"{self.address} ({self.latitude}, {self.longitude})"

# Fire report model
class FireReport(models.Model):
    description = models.TextField()
    location = models.ForeignKey(Location,null=True,blank=True, on_delete=models.CASCADE)
    submitted_by = models.ForeignKey(AppUser, on_delete=models.SET_NULL, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    timestamp = models.DateTimeField(auto_now_add=True)
    assigned_station = models.ForeignKey(FireStation, null=True, blank=True, on_delete=models.SET_NULL)
    assigned_operator = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)  # ✅ Add this line
    assigned_driver=models.ForeignKey(eunitDriver, null=True, blank=True, on_delete=models.SET_NULL)
    operator_status = models.CharField(
        max_length=20,
        choices=[('registered', 'Registered'), ('assigned', 'Assigned')],
        default='registered'
    )

    def __str__(self):
        return f"Fire Report #{self.id}"
    

class MedicalReport(models.Model):
     description = models.TextField()
     location = models.ForeignKey(Location,null=True,blank=True, on_delete=models.CASCADE)
     submitted_by = models.ForeignKey(AppUser, on_delete=models.SET_NULL, null=True)
     status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
     timestamp = models.DateTimeField(auto_now_add=True)
     assigned_hospital = models.ForeignKey(Hospital, null=True, blank=True, on_delete=models.SET_NULL)
     assigned_driver=models.ForeignKey(eunitDriver, null=True, blank=True, on_delete=models.SET_NULL)
     assigned_operator = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)  # ✅ Add this line
     operator_status = models.CharField(
        max_length=20,
        choices=[('registered', 'Registered'), ('assigned', 'Assigned')],
        default='registered'
     )
     category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        default='moderate'
     )
     ai_advice = models.TextField(null=True, blank=True)

     def __str__(self):
        return f"Medical Report #{self.id}"


class PoliceReport(models.Model):
    description = models.TextField()
    location = models.ForeignKey(Location, null=True, blank=True, on_delete=models.CASCADE)
    submitted_by = models.ForeignKey(AppUser, on_delete=models.SET_NULL, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    timestamp = models.DateTimeField(auto_now_add=True)
    assigned_station = models.ForeignKey(PoliceStation, null=True, blank=True, on_delete=models.SET_NULL)
    assigned_operator = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    assigned_driver = models.ForeignKey(eunitDriver, null=True, blank=True, on_delete=models.SET_NULL)
    operator_status = models.CharField(
        max_length=20,
        choices=[('registered', 'Registered'), ('assigned', 'Assigned')],
        default='registered'
    )
    anonymous = models.BooleanField(default=False)
    media_file = models.FileField(upload_to='police_reports/', null=True, blank=True)
    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        default='moderate'
    )

    def __str__(self):
        return f"Police Report #{self.id}"