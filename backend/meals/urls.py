from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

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


urlpatterns = [
    path("register/", CustomerRegistrationView.as_view(), name="customer-register"),
    path("login/", LoginView.as_view(), name="login"),
    path("token/", LoginView.as_view(), name="token-obtain-pair"),
    path("token/refresh/", PublicTokenRefreshView.as_view(), name="token-refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
]
