from django import forms
from .models import PoliceStation

POSTAL_CHOICES = [
    ('5174', 'Ramna'),
    ('1126', 'Dhanmondi'),
    ('9373', 'Shahbag'),
    ('7312', 'New Market'),
    ('3134', 'Lalbagh'),
    ('1337', 'Kotwali'),
    ('3456', 'Hazaribagh'),
    ('6785', 'Kamrangirchar'),
]

class PoliceStationForm(forms.ModelForm):
    postal_code = forms.ChoiceField(choices=POSTAL_CHOICES)
    latitude = forms.FloatField(required=False, widget=forms.HiddenInput())
    longitude = forms.FloatField(required=False, widget=forms.HiddenInput())
    address = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = PoliceStation
        fields = ['station_id', 'name', 'postal_code', 'latitude', 'longitude', 'address']
        labels = {'name': 'Station Name'}

    def clean_station_id(self):
        station_id = self.cleaned_data['station_id']
        if PoliceStation.objects.filter(station_id=station_id).exists():
            raise forms.ValidationError("🚫 A station with this ID already exists.")
        return station_id


