from rest_framework import serializers


class HealthCheckResponseSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=("ok",))
    service = serializers.CharField()
