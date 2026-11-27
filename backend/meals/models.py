from django.conf import settings
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        normalized_email = self.normalize_email(email).strip().lower()
        user = self.model(email=normalized_email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        if extra_fields.get("role", "platform_admin") != "platform_admin":
            raise ValueError("A superuser must have the platform administrator role.")
        extra_fields["role"] = "platform_admin"
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("A superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("A superuser must have is_superuser=True.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        PLATFORM_ADMIN = "platform_admin", "Platform administrator"
        CUSTOMER = "customer", "Customer"
        CANTEEN_OWNER = "canteen_owner", "Canteen owner"
        CHEF = "chef", "Chef"

    full_name = models.CharField(max_length=180)
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]
    objects = UserManager()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(role__in=("platform_admin", "customer", "canteen_owner", "chef")),
                name="user_role_is_valid",
            ),
            models.UniqueConstraint(Lower("email"), name="uniq_user_email_ci"),
        ]

    def __str__(self):
        return self.email


class Canteen(models.Model):
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    address = models.TextField()
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_canteens",
    )
    contact_number = models.CharField(max_length=32)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class CanteenMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        MANAGER = "manager", "Manager"
        CHEF = "chef", "Chef"
        STAFF = "staff", "Staff"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="canteen_memberships",
    )
    canteen = models.ForeignKey(Canteen, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.STAFF)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("user", "canteen"), name="uniq_canteen_membership"),
            models.CheckConstraint(
                condition=Q(role__in=("owner", "manager", "chef", "staff")),
                name="canteen_membership_role_valid",
            ),
        ]

    def __str__(self):
        return f"{self.user} — {self.canteen} ({self.role})"


class Dish(models.Model):
    class Category(models.TextChoices):
        BREAKFAST = "breakfast", "Breakfast"
        LUNCH = "lunch", "Lunch"
        DINNER = "dinner", "Dinner"
        SNACK = "snack", "Snack"
        BEVERAGE = "beverage", "Beverage"
        OTHER = "other", "Other"

    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="dishes/", blank=True)
    category = models.CharField(max_length=16, choices=Category.choices, default=Category.OTHER)
    is_vegetarian = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name",)
        constraints = [
            models.CheckConstraint(
                condition=Q(category__in=("breakfast", "lunch", "dinner", "snack", "beverage", "other")),
                name="dish_category_is_valid",
            ),
        ]

    def __str__(self):
        return self.name


class DailyMenu(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        OPEN = "open", "Open for voting"
        CLOSED = "closed", "Voting closed"

    canteen = models.ForeignKey(Canteen, on_delete=models.CASCADE, related_name="daily_menus")
    menu_date = models.DateField()
    voting_deadline = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-menu_date",)
        constraints = [
            models.UniqueConstraint(fields=("canteen", "menu_date"), name="uniq_canteen_menu_date"),
            models.CheckConstraint(
                condition=Q(status__in=("draft", "open", "closed")),
                name="daily_menu_status_is_valid",
            ),
        ]

    def __str__(self):
        return f"{self.canteen} — {self.menu_date}"

    def clean(self):
        super().clean()
        if self.pk and self.options.count() != 4:
            raise ValidationError({"options": "A daily menu must contain exactly four dish options."})


class MenuOption(models.Model):
    daily_menu = models.ForeignKey(DailyMenu, on_delete=models.CASCADE, related_name="options")
    dish = models.ForeignKey(Dish, on_delete=models.PROTECT, related_name="menu_options")
    display_order = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ("display_order",)
        constraints = [
            models.UniqueConstraint(
                fields=("daily_menu", "dish"), name="uniq_dish_per_daily_menu"
            ),
            models.UniqueConstraint(
                fields=("daily_menu", "display_order"), name="uniq_menu_option_order"
            ),
            models.CheckConstraint(
                condition=Q(display_order__gte=1) & Q(display_order__lte=4),
                name="menu_option_order_1_to_4",
            ),
        ]

    def __str__(self):
        return f"{self.daily_menu}: {self.dish}"


class Vote(models.Model):
    daily_menu = models.ForeignKey(DailyMenu, on_delete=models.CASCADE, related_name="votes")
    menu_option = models.ForeignKey(MenuOption, on_delete=models.PROTECT, related_name="votes")
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="meal_votes",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("daily_menu", "customer"), name="uniq_customer_vote_per_menu"
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}
        if self.daily_menu_id and self.menu_option_id:
            if self.menu_option.daily_menu_id != self.daily_menu_id:
                errors["menu_option"] = "The selected option must belong to this daily menu."
            if self.daily_menu.voting_deadline <= timezone.now():
                errors["daily_menu"] = "Voting has closed for this daily menu."
        if self.customer_id and self.customer.role != User.Role.CUSTOMER:
            errors["customer"] = "Only customers can vote."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.customer} voted for {self.menu_option}"


class MealFeedback(models.Model):
    canteen = models.ForeignKey(Canteen, on_delete=models.PROTECT, related_name="feedback")
    dish = models.ForeignKey(Dish, on_delete=models.PROTECT, related_name="feedback")
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="meal_feedback",
    )
    rating = models.PositiveSmallIntegerField()
    comment = models.TextField(blank=True)
    meal_date = models.DateField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(rating__gte=1) & Q(rating__lte=5),
                name="meal_feedback_rating_1_to_5",
            ),
            models.UniqueConstraint(
                fields=("dish", "customer", "meal_date"), name="uniq_customer_dish_feedback_day"
            ),
        ]

    def __str__(self):
        return f"{self.dish} — {self.rating}/5"
