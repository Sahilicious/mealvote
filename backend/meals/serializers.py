import re

from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .menu_services import update_daily_menu
from .models import Canteen, CanteenMembership, DailyMenu, Dish, MealFeedback, MenuOption, User, Vote


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "full_name", "email", "role", "is_active", "created_at")
        read_only_fields = ("id", "email", "role", "is_active", "created_at")


class CustomerRegistrationResponseSerializer(serializers.Serializer):
    full_name = serializers.CharField()
    email = serializers.EmailField()


class LoginResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    user = UserProfileSerializer()


class TokenRefreshResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField(required=False)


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


class PublicCanteenSerializer(serializers.ModelSerializer):
    """Public fields shown to a diner; never exposes owner account details."""

    class Meta:
        model = Canteen
        fields = ("id", "name", "description", "address", "contact_number", "is_active", "created_at")
        read_only_fields = fields

class CanteenStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class CanteenQRCodeSerializer(serializers.Serializer):
    canteen_id = serializers.IntegerField()
    url = serializers.URLField()
    is_active = serializers.BooleanField()
    image_data_url = serializers.CharField(allow_null=True)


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


class MenuOptionReadSerializer(serializers.ModelSerializer):
    dish_name = serializers.CharField(source="dish.name", read_only=True)

    class Meta:
        model = MenuOption
        fields = ("id", "dish", "dish_name", "display_order")
        read_only_fields = fields


class DailyMenuReadSerializer(serializers.ModelSerializer):
    canteen_name = serializers.CharField(source="canteen.name", read_only=True)
    options = MenuOptionReadSerializer(many=True, read_only=True)

    class Meta:
        model = DailyMenu
        fields = (
            "id",
            "canteen",
            "canteen_name",
            "menu_date",
            "voting_deadline",
            "status",
            "created_at",
            "options",
        )
        read_only_fields = fields


class DailyMenuWriteSerializer(serializers.ModelSerializer):
    options = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Dish.objects.all(),
        write_only=True,
        required=True,
    )

    class Meta:
        model = DailyMenu
        fields = ("menu_date", "voting_deadline", "options")

    def validate_menu_date(self, value):
        if value < timezone.localdate():
            raise serializers.ValidationError("Menu date cannot be in the past.")
        return value

    def validate_voting_deadline(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Voting deadline must be in the future.")
        return value

    def validate_options(self, dishes):
        if len(dishes) != 4:
            raise serializers.ValidationError("A daily menu must contain exactly four dishes.")
        dish_ids = [dish.pk for dish in dishes]
        if len(set(dish_ids)) != 4:
            raise serializers.ValidationError("A dish cannot appear more than once in a menu.")
        return dishes

    @transaction.atomic
    def create(self, validated_data):
        dishes = validated_data.pop("options")
        menu = DailyMenu.objects.create(**validated_data)
        MenuOption.objects.bulk_create(
            [
                MenuOption(daily_menu=menu, dish=dish, display_order=index)
                for index, dish in enumerate(dishes, start=1)
            ]
        )
        return menu

    def update(self, instance, validated_data):
        return update_daily_menu(instance, validated_data)


class CastVoteSerializer(serializers.Serializer):
    menu_option_id = serializers.PrimaryKeyRelatedField(
        source="menu_option",
        queryset=MenuOption.objects.all(),
    )


class VoteReadSerializer(serializers.ModelSerializer):
    menu_option_id = serializers.IntegerField(read_only=True)
    dish_id = serializers.IntegerField(source="menu_option.dish_id", read_only=True)
    dish_name = serializers.CharField(source="menu_option.dish.name", read_only=True)

    class Meta:
        model = Vote
        fields = ("id", "daily_menu", "menu_option_id", "dish_id", "dish_name", "created_at", "updated_at")
        read_only_fields = fields


class VoteResultOptionSerializer(serializers.Serializer):
    option_id = serializers.IntegerField()
    dish_id = serializers.IntegerField()
    dish_name = serializers.CharField()
    display_order = serializers.IntegerField()
    vote_count = serializers.IntegerField()


class VoteResultsSerializer(serializers.Serializer):
    menu_id = serializers.IntegerField()
    canteen_id = serializers.IntegerField()
    canteen_name = serializers.CharField()
    menu_date = serializers.DateField()
    voting_deadline = serializers.DateTimeField()
    menu_status = serializers.CharField()
    voting_status = serializers.ChoiceField(choices=("open", "closed"))
    total_vote_count = serializers.IntegerField()
    options = VoteResultOptionSerializer(many=True)
    winner_status = serializers.ChoiceField(choices=("winner", "tie", "no_votes"))
    winning_options = VoteResultOptionSerializer(many=True)


class ChefResultsPageSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    results = VoteResultsSerializer(many=True)


class MenuFeedbackWriteSerializer(serializers.Serializer):
    menu_option_id = serializers.PrimaryKeyRelatedField(
        source="menu_option",
        queryset=MenuOption.objects.all(),
    )
    rating = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(max_length=2000, allow_blank=True, required=False, default="")


class MenuFeedbackUpdateSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5, required=False)
    comment = serializers.CharField(max_length=2000, allow_blank=True, required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Provide a rating or comment to update.")
        return attrs


class MealFeedbackFilterSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    rating = serializers.IntegerField(required=False, min_value=1, max_value=5)


class CanteenAnalyticsFilterSerializer(serializers.Serializer):
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    dish_id = serializers.IntegerField(required=False, min_value=1)
    menu_id = serializers.IntegerField(required=False, min_value=1)

    def validate(self, attrs):
        start_date = attrs.get("start_date")
        end_date = attrs.get("end_date")
        if start_date and end_date and start_date > end_date:
            raise serializers.ValidationError({"end_date": "End date must be on or after start date."})
        if start_date and end_date and (end_date - start_date).days > 366:
            raise serializers.ValidationError({"end_date": "Date ranges cannot exceed 367 calendar days."})
        return attrs


class AnalyticsOptionEstimateSerializer(serializers.Serializer):
    option_id = serializers.IntegerField()
    dish_id = serializers.IntegerField()
    dish_name = serializers.CharField()
    category = serializers.CharField()
    display_order = serializers.IntegerField()
    estimated_votes = serializers.FloatField()
    same_dish_history_count = serializers.IntegerField()
    prior_history_count = serializers.IntegerField()
    prior_source = serializers.CharField()
    confidence = serializers.ChoiceField(choices=("high", "medium", "low", "none"))
    explanation = serializers.CharField()


class AnalyticsDemandEstimateSerializer(serializers.Serializer):
    menu_id = serializers.IntegerField()
    menu_date = serializers.DateField()
    menu_status = serializers.CharField()
    total_estimated_votes = serializers.FloatField()
    options = AnalyticsOptionEstimateSerializer(many=True)
    interpretation = serializers.CharField()


class AnalyticsOptionComparisonSerializer(serializers.Serializer):
    option_id = serializers.IntegerField()
    dish_id = serializers.IntegerField()
    dish_name = serializers.CharField()
    estimated_votes = serializers.FloatField()
    actual_votes = serializers.IntegerField()
    confidence = serializers.CharField()


class AnalyticsVoteDateSerializer(serializers.Serializer):
    date = serializers.DateField()
    vote_count = serializers.IntegerField()


class AnalyticsPopularDishSerializer(serializers.Serializer):
    dish_id = serializers.IntegerField()
    dish_name = serializers.CharField()
    category = serializers.CharField()
    vote_count = serializers.IntegerField()
    average_rating = serializers.FloatField(allow_null=True)
    rating_count = serializers.IntegerField()


class AnalyticsOptionDistributionSerializer(serializers.Serializer):
    menu_id = serializers.IntegerField()
    menu_date = serializers.DateField()
    dish_id = serializers.IntegerField()
    dish_name = serializers.CharField()
    display_order = serializers.IntegerField()
    vote_count = serializers.IntegerField()


class AnalyticsWinnerTrendsSerializer(serializers.Serializer):
    outcomes = serializers.DictField(child=serializers.IntegerField())
    winning_dishes = serializers.ListField(child=serializers.DictField())


class AnalyticsSatisfactionSerializer(serializers.Serializer):
    average_rating = serializers.FloatField(allow_null=True)
    rating_count = serializers.IntegerField()


class AnalyticsMenuComparisonSerializer(serializers.Serializer):
    menu_id = serializers.IntegerField()
    menu_date = serializers.DateField()
    options = AnalyticsOptionComparisonSerializer(many=True)


class AnalyticsMethodSerializer(serializers.Serializer):
    history_days = serializers.IntegerField()
    same_dish_minimum_for_medium_confidence = serializers.IntegerField()
    same_dish_high_confidence_threshold = serializers.IntegerField()
    prior_strength_observations = serializers.IntegerField()
    recency_half_life_days = serializers.IntegerField()
    note = serializers.CharField()


class CanteenAnalyticsResponseSerializer(serializers.Serializer):
    canteen_id = serializers.IntegerField()
    canteen_name = serializers.CharField()
    filters = serializers.DictField(child=serializers.JSONField())
    historical_votes_by_date = AnalyticsVoteDateSerializer(many=True)
    popular_dishes = AnalyticsPopularDishSerializer(many=True)
    recent_option_distribution = AnalyticsOptionDistributionSerializer(many=True)
    average_voting_participation = serializers.FloatField(allow_null=True)
    completed_menu_count = serializers.IntegerField()
    winner_trends = AnalyticsWinnerTrendsSerializer()
    customer_satisfaction = AnalyticsSatisfactionSerializer()
    demand_estimates = AnalyticsDemandEstimateSerializer(many=True)
    estimate_vs_actual = AnalyticsMenuComparisonSerializer(many=True)
    estimation_method = AnalyticsMethodSerializer()


class MealFeedbackReadSerializer(serializers.ModelSerializer):
    canteen_id = serializers.IntegerField(read_only=True)
    canteen_name = serializers.CharField(source="canteen.name", read_only=True)
    dish_id = serializers.IntegerField(read_only=True)
    dish_name = serializers.CharField(source="dish.name", read_only=True)

    class Meta:
        model = MealFeedback
        fields = (
            "id",
            "canteen_id",
            "canteen_name",
            "dish_id",
            "dish_name",
            "rating",
            "comment",
            "meal_date",
        )
        read_only_fields = fields

