from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from .serializers import HealthCheckResponseSerializer


class HealthCheckView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(operation_id="health_check_retrieve", responses={200: HealthCheckResponseSerializer})
    def get(self, request):
        return Response({"status": "ok", "service": "mealvote-api"})
