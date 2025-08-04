from django import forms
from .models import  Hospital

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
class HospitalForm(forms.ModelForm):
    postal_code = forms.ChoiceField(choices=POSTAL_CHOICES)

    class Meta:
        model = Hospital
        fields = ['hospital_id', 'name', 'postal_code']
        labels = {'name': 'Hospital Name'}

    def clean_hospital_id(self):
        hospital_id = self.cleaned_data['hospital_id']
        if Hospital.objects.filter(hospital_id=hospital_id).exists():
            raise forms.ValidationError("🚫 A hospital with this ID already exists.")
        return hospital_id
