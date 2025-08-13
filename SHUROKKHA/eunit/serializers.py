from rest_framework import serializers
from .models import eunitDriver

class EunitDriverSerializer(serializers.ModelSerializer):
    class Meta:
        model = eunitDriver
        fields = [
            'id', 'first_name', 'last_name', 'username', 'unit_id', 
            'phone_number', 'is_available', 'hospital', 'fire', 
            'latitude', 'longitude', 'address', 'nid_number',
            'license_number', 'license_validity', 'dob', 'created_at'
        ]
        extra_kwargs = {
            'password': {'write_only': True},
        }

class EunitDriverLocationUpdateSerializer(serializers.Serializer):
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()
    is_available = serializers.BooleanField()

class ReportStatusUpdateSerializer(serializers.Serializer):
    report_id = serializers.IntegerField()
    report_type = serializers.ChoiceField(choices=['fire', 'medical', 'police'])
    status = serializers.ChoiceField(choices=['accepted', 'pending', 'completed'])
