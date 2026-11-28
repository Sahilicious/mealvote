from django.urls import path
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.views import TokenRefreshView

from .serializers import TokenRefreshResponseSerializer

from .views import (
    ChangePasswordView,
    CustomerRegistrationView,
    LoginView,
    LogoutView,
    ProfileView,
)


class PublicTokenRefreshView(TokenRefreshView):
    authentication_classes = []
    permission_classes = []

    @extend_schema(
        request=TokenRefreshSerializer,
        responses={
            200: TokenRefreshResponseSerializer,
            401: OpenApiResponse(description="Refresh token is invalid, expired, or blacklisted."),
        },
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


urlpatterns = [
    path("register/", CustomerRegistrationView.as_view(), name="customer-register"),
    path("login/", LoginView.as_view(), name="login"),
    path("token/", LoginView.as_view(), name="token-obtain-pair"),
    path("token/refresh/", PublicTokenRefreshView.as_view(), name="token-refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
]
