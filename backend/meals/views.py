from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.filters import SearchFilter
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Canteen, CanteenMembership, User
from .permissions import CanViewCanteen, IsCanteenOwner, filter_canteen_queryset
from .serializers import (
    CanteenMemberSerializer,
    CanteenSerializer,
    CanteenStatusSerializer,
    ChefAssignmentSerializer,
    ChangePasswordSerializer,
    CustomerRegistrationSerializer,
    EmailTokenObtainPairSerializer,
    LogoutSerializer,
    UserProfileSerializer,
)


class CustomerRegistrationView(generics.CreateAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = CustomerRegistrationSerializer


class LoginView(TokenObtainPairView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = EmailTokenObtainPairSerializer


class ProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserProfileSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = LogoutSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            refresh = RefreshToken(serializer.validated_data["refresh"])
            if str(refresh.get("user_id")) != str(request.user.pk):
                raise PermissionDenied("The refresh token does not belong to this account.")
            refresh.blacklist()
        except TokenError as exc:
            return Response({"detail": "Invalid or expired refresh token."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_205_RESET_CONTENT)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])

        for token in OutstandingToken.objects.filter(user=user).iterator():
            BlacklistedToken.objects.get_or_create(token=token)

        return Response({"detail": "Password changed successfully."}, status=status.HTTP_200_OK)


class CanteenListCreateView(generics.ListCreateAPIView):
    serializer_class = CanteenSerializer
    filter_backends = (SearchFilter,)
    search_fields = ("name",)
    pagination_class = PageNumberPagination

    def get_permissions(self):
        permission_class = IsCanteenOwner if self.request.method == "POST" else IsAuthenticated
        return [permission_class()]

    def get_queryset(self):
        queryset = Canteen.objects.select_related("owner").all()
        if self.request.user.role == User.Role.CUSTOMER:
            queryset = queryset.filter(is_active=True)
        else:
            queryset = filter_canteen_queryset(queryset, self.request.user)
        return queryset.order_by("id")

    def perform_create(self, serializer):
        with transaction.atomic():
            canteen = serializer.save(owner=self.request.user)
            CanteenMembership.objects.update_or_create(
                canteen=canteen,
                user=self.request.user,
                defaults={"role": CanteenMembership.Role.OWNER},
            )


class CanteenDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = CanteenSerializer
    http_method_names = ("get", "put", "patch", "head", "options")

    def get_permissions(self):
        permission_class = (
            CanViewCanteen
            if self.request.method in ("GET", "HEAD")
            else IsCanteenOwner
        )
        return [permission_class()]

    def get_queryset(self):
        queryset = Canteen.objects.select_related("owner").all()
        if self.request.user.role == User.Role.CUSTOMER:
            return queryset.filter(is_active=True)
        return filter_canteen_queryset(queryset, self.request.user)


class CanteenStatusView(APIView):
    permission_classes = [IsCanteenOwner]

    def patch(self, request, canteen_id):
        canteen = get_object_or_404(Canteen.objects.select_related("owner"), pk=canteen_id)
        self.check_object_permissions(request, canteen)
        serializer = CanteenStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        canteen.is_active = serializer.validated_data["is_active"]
        canteen.save(update_fields=("is_active",))
        return Response(CanteenSerializer(canteen).data, status=status.HTTP_200_OK)


class CanteenChefAssignmentView(APIView):
    permission_classes = [IsCanteenOwner]

    def post(self, request, canteen_id):
        canteen = get_object_or_404(Canteen, pk=canteen_id)
        self.check_object_permissions(request, canteen)
        serializer = ChefAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        chef = serializer.validated_data["chef"]
        membership, created = CanteenMembership.objects.get_or_create(
            canteen=canteen,
            user=chef,
            defaults={"role": CanteenMembership.Role.CHEF},
        )
        if not created and membership.role == CanteenMembership.Role.OWNER:
            return Response(
                {"detail": "The canteen owner cannot be assigned as a chef."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not created and membership.role != CanteenMembership.Role.CHEF:
            membership.role = CanteenMembership.Role.CHEF
            membership.save(update_fields=("role",))
        response_status = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(CanteenMemberSerializer(membership).data, status=response_status)

    def delete(self, request, canteen_id, chef_id):
        canteen = get_object_or_404(Canteen, pk=canteen_id)
        self.check_object_permissions(request, canteen)
        membership = get_object_or_404(
            CanteenMembership.objects.select_related("user"),
            canteen=canteen,
            user_id=chef_id,
            user__role=User.Role.CHEF,
            role=CanteenMembership.Role.CHEF,
        )
        membership.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CanteenMemberListView(generics.ListAPIView):
    serializer_class = CanteenMemberSerializer
    permission_classes = [IsCanteenOwner]
    pagination_class = PageNumberPagination

    def get_canteen(self):
        canteen = get_object_or_404(Canteen, pk=self.kwargs["canteen_id"])
        self.check_object_permissions(self.request, canteen)
        return canteen

    def get_queryset(self):
        return (
            CanteenMembership.objects.select_related("user")
            .filter(canteen=self.get_canteen())
            .order_by("id")
        )
