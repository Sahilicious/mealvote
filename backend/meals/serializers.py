import re

from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Canteen, CanteenMembership, User


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "full_name", "email", "role", "is_active", "created_at")
        read_only_fields = ("id", "email", "role", "is_active", "created_at")


class CustomerRegistrationSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=180, trim_whitespace=True)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False, min_length=8)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    privileged_fields = {"role", "is_staff", "is_superuser", "is_active", "groups", "user_permissions"}

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        supplied_privileged_fields = self.privileged_fields.intersection(self.initial_data)
        if supplied_privileged_fields:
            raise serializers.ValidationError(
                {
                    field: "This field is assigned by the platform and cannot be provided."
                    for field in sorted(supplied_privileged_fields)
                }
            )
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        candidate = User(full_name=attrs["full_name"], email=attrs["email"])
        validate_password(attrs["password"], user=candidate)
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        password = validated_data.pop("password")
        try:
            with transaction.atomic():
                return User.objects.create_user(
                    password=password,
                    role=User.Role.CUSTOMER,
                    **validated_data,
                )
        except IntegrityError as exc:
            if User.objects.filter(email__iexact=validated_data["email"]).exists():
                raise serializers.ValidationError(
                    {"email": "An account with this email already exists."}
                ) from exc
            raise


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserProfileSerializer(self.user).data
        return data


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False, min_length=8)

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("The current password is incorrect.")
        return value

    def validate_new_password(self, value):
        validate_password(value, user=self.context["request"].user)
        return value

    def validate(self, attrs):
        if attrs["old_password"] == attrs["new_password"]:
            raise serializers.ValidationError(
                {"new_password": "Choose a password different from the current password."}
            )
        return attrs


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(write_only=True, trim_whitespace=False)


class CanteenSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(source="owner.full_name", read_only=True)

    class Meta:
        model = Canteen
        fields = (
            "id",
            "name",
            "description",
            "address",
            "owner",
            "owner_name",
            "contact_number",
            "is_active",
            "created_at",
        )
        read_only_fields = ("id", "owner", "owner_name", "is_active", "created_at")

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("A canteen name is required.")
        return value

    def validate_address(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("A canteen address is required.")
        return value

    def validate_contact_number(self, value):
        value = value.strip()
        digits = re.sub(r"\D", "", value)
        if not re.fullmatch(r"\+?[0-9][0-9\s().-]*", value) or not 7 <= len(digits) <= 15:
            raise serializers.ValidationError("Enter a valid contact number.")
        return value


class CanteenStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class ChefAssignmentSerializer(serializers.Serializer):
    chef_id = serializers.PrimaryKeyRelatedField(
        source="chef",
        queryset=User.objects.filter(role=User.Role.CHEF, is_active=True),
    )


class CanteenMemberSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = CanteenMembership
        fields = ("id", "user_id", "full_name", "email", "role", "created_at")
        read_only_fields = fields

