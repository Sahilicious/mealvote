import django.contrib.auth.base_user
import django.db.models.deletion
import meals.models
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q


FOUR_OPTIONS_FUNCTION = """
CREATE FUNCTION mealvote_validate_menu_option_count() RETURNS trigger AS $$
DECLARE
    target_menu_id bigint;
    option_count integer;
BEGIN
    IF TG_TABLE_NAME = 'meals_dailymenu' THEN
        target_menu_id := NEW.id;
        IF EXISTS (SELECT 1 FROM meals_dailymenu WHERE id = target_menu_id) THEN
            SELECT COUNT(*) INTO option_count FROM meals_menuoption WHERE daily_menu_id = target_menu_id;
            IF option_count <> 4 THEN
                RAISE EXCEPTION 'A daily menu must contain exactly four dish options (menu id % has %).', target_menu_id, option_count
                    USING ERRCODE = '23514', CONSTRAINT = 'mealvote_daily_menu_exactly_four';
            END IF;
        END IF;
    ELSE
        IF TG_OP <> 'DELETE' THEN
            target_menu_id := NEW.daily_menu_id;
            IF EXISTS (SELECT 1 FROM meals_dailymenu WHERE id = target_menu_id) THEN
                SELECT COUNT(*) INTO option_count FROM meals_menuoption WHERE daily_menu_id = target_menu_id;
                IF option_count <> 4 THEN
                    RAISE EXCEPTION 'A daily menu must contain exactly four dish options (menu id % has %).', target_menu_id, option_count
                        USING ERRCODE = '23514', CONSTRAINT = 'mealvote_daily_menu_exactly_four';
                END IF;
            END IF;
        END IF;
        IF TG_OP = 'DELETE' OR (TG_OP = 'UPDATE' AND OLD.daily_menu_id <> NEW.daily_menu_id) THEN
            target_menu_id := OLD.daily_menu_id;
            IF EXISTS (SELECT 1 FROM meals_dailymenu WHERE id = target_menu_id) THEN
                SELECT COUNT(*) INTO option_count FROM meals_menuoption WHERE daily_menu_id = target_menu_id;
                IF option_count <> 4 THEN
                    RAISE EXCEPTION 'A daily menu must contain exactly four dish options (menu id % has %).', target_menu_id, option_count
                        USING ERRCODE = '23514', CONSTRAINT = 'mealvote_daily_menu_exactly_four';
                END IF;
            END IF;
        END IF;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE CONSTRAINT TRIGGER mealvote_daily_menu_exactly_four
AFTER INSERT OR UPDATE ON meals_dailymenu
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION mealvote_validate_menu_option_count();

CREATE CONSTRAINT TRIGGER mealvote_menu_option_exactly_four
AFTER INSERT OR UPDATE OR DELETE ON meals_menuoption
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION mealvote_validate_menu_option_count();
"""

FOUR_OPTIONS_REVERSE = """
DROP TRIGGER IF EXISTS mealvote_menu_option_exactly_four ON meals_menuoption;
DROP TRIGGER IF EXISTS mealvote_daily_menu_exactly_four ON meals_dailymenu;
DROP FUNCTION IF EXISTS mealvote_validate_menu_option_count();
"""

VOTE_VALIDATION_FUNCTION = """
CREATE FUNCTION mealvote_validate_vote() RETURNS trigger AS $$
DECLARE
    option_menu_id bigint;
    vote_deadline timestamp with time zone;
BEGIN
    SELECT daily_menu_id INTO option_menu_id
      FROM meals_menuoption WHERE id = NEW.menu_option_id;
    IF option_menu_id IS DISTINCT FROM NEW.daily_menu_id THEN
        RAISE EXCEPTION 'The selected menu option must belong to the vote daily menu.'
            USING ERRCODE = '23514', CONSTRAINT = 'vote_menu_option_matches_menu';
    END IF;

    SELECT voting_deadline INTO vote_deadline
      FROM meals_dailymenu WHERE id = NEW.daily_menu_id;
    IF vote_deadline <= statement_timestamp() THEN
        RAISE EXCEPTION 'Voting has closed for this daily menu.'
            USING ERRCODE = '23514', CONSTRAINT = 'vote_before_deadline';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER mealvote_vote_validity
BEFORE INSERT OR UPDATE ON meals_vote
FOR EACH ROW EXECUTE FUNCTION mealvote_validate_vote();
"""

VOTE_VALIDATION_REVERSE = """
DROP TRIGGER IF EXISTS mealvote_vote_validity ON meals_vote;
DROP FUNCTION IF EXISTS mealvote_validate_vote();
"""


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.CreateModel(
            name="User",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("password", models.CharField(max_length=128, verbose_name="password")),
                ("last_login", models.DateTimeField(blank=True, null=True, verbose_name="last login")),
                ("is_superuser", models.BooleanField(default=False, help_text="Designates that this user has all permissions without explicitly assigning them.", verbose_name="superuser status")),
                ("full_name", models.CharField(max_length=180)),
                ("email", models.EmailField(max_length=254, unique=True)),
                ("role", models.CharField(choices=[("customer", "Customer"), ("canteen_owner", "Canteen owner")], default="customer", max_length=20)),
                ("is_active", models.BooleanField(default=True)),
                ("is_staff", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("groups", models.ManyToManyField(blank=True, help_text="The groups this user belongs to. A user will get all permissions granted to each of their groups.", related_name="user_set", related_query_name="user", to="auth.group", verbose_name="groups")),
                ("user_permissions", models.ManyToManyField(blank=True, help_text="Specific permissions for this user.", related_name="user_set", related_query_name="user", to="auth.permission", verbose_name="user permissions")),
            ],
            managers=[("objects", meals.models.UserManager())],
        ),
        migrations.CreateModel(
            name="Dish",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=160)),
                ("description", models.TextField(blank=True)),
                ("image", models.ImageField(blank=True, upload_to="dishes/")),
                ("category", models.CharField(choices=[("breakfast", "Breakfast"), ("lunch", "Lunch"), ("dinner", "Dinner"), ("snack", "Snack"), ("beverage", "Beverage"), ("other", "Other")], default="other", max_length=16)),
                ("is_vegetarian", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ("name",)},
        ),
        migrations.CreateModel(
            name="Canteen",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=160)),
                ("description", models.TextField(blank=True)),
                ("address", models.TextField()),
                ("contact_number", models.CharField(max_length=32)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="owned_canteens", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="DailyMenu",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("menu_date", models.DateField()),
                ("voting_deadline", models.DateTimeField()),
                ("status", models.CharField(choices=[("draft", "Draft"), ("open", "Open for voting"), ("closed", "Voting closed")], default="draft", max_length=10)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("canteen", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="daily_menus", to="meals.canteen")),
            ],
            options={"ordering": ("-menu_date",)},
        ),
        migrations.CreateModel(
            name="CanteenMembership",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("role", models.CharField(choices=[("owner", "Owner"), ("manager", "Manager"), ("staff", "Staff")], default="staff", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("canteen", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="memberships", to="meals.canteen")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="canteen_memberships", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="MealFeedback",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("rating", models.PositiveSmallIntegerField()),
                ("comment", models.TextField(blank=True)),
                ("meal_date", models.DateField()),
                ("canteen", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="feedback", to="meals.canteen")),
                ("customer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="meal_feedback", to=settings.AUTH_USER_MODEL)),
                ("dish", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="feedback", to="meals.dish")),
            ],
        ),
        migrations.CreateModel(
            name="MenuOption",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("display_order", models.PositiveSmallIntegerField()),
                ("daily_menu", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="options", to="meals.dailymenu")),
                ("dish", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="menu_options", to="meals.dish")),
            ],
            options={"ordering": ("display_order",)},
        ),
        migrations.CreateModel(
            name="Vote",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("customer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="meal_votes", to=settings.AUTH_USER_MODEL)),
                ("daily_menu", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="votes", to="meals.dailymenu")),
                ("menu_option", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="votes", to="meals.menuoption")),
            ],
        ),
        migrations.AddConstraint(model_name="canteenmembership", constraint=models.UniqueConstraint(fields=("user", "canteen"), name="uniq_canteen_membership")),
        migrations.AddConstraint(model_name="canteenmembership", constraint=models.CheckConstraint(condition=Q(role__in=("owner", "manager", "staff")), name="canteen_membership_role_valid")),
        migrations.AddConstraint(model_name="dailymenu", constraint=models.UniqueConstraint(fields=("canteen", "menu_date"), name="uniq_canteen_menu_date")),
        migrations.AddConstraint(model_name="dailymenu", constraint=models.CheckConstraint(condition=Q(status__in=("draft", "open", "closed")), name="daily_menu_status_is_valid")),
        migrations.AddConstraint(model_name="dish", constraint=models.CheckConstraint(condition=Q(category__in=("breakfast", "lunch", "dinner", "snack", "beverage", "other")), name="dish_category_is_valid")),
        migrations.AddConstraint(model_name="mealfeedback", constraint=models.CheckConstraint(condition=Q(rating__gte=1) & Q(rating__lte=5), name="meal_feedback_rating_1_to_5")),
        migrations.AddConstraint(model_name="mealfeedback", constraint=models.UniqueConstraint(fields=("dish", "customer", "meal_date"), name="uniq_customer_dish_feedback_day")),
        migrations.AddConstraint(model_name="menuoption", constraint=models.UniqueConstraint(fields=("daily_menu", "dish"), name="uniq_dish_per_daily_menu")),
        migrations.AddConstraint(model_name="menuoption", constraint=models.UniqueConstraint(fields=("daily_menu", "display_order"), name="uniq_menu_option_order")),
        migrations.AddConstraint(model_name="menuoption", constraint=models.CheckConstraint(condition=Q(display_order__gte=1) & Q(display_order__lte=4), name="menu_option_order_1_to_4")),
        migrations.AddConstraint(model_name="vote", constraint=models.UniqueConstraint(fields=("daily_menu", "customer"), name="uniq_customer_vote_per_menu")),
        migrations.AddConstraint(model_name="user", constraint=models.CheckConstraint(condition=Q(role__in=("customer", "canteen_owner")), name="user_role_is_valid")),
        migrations.RunSQL(FOUR_OPTIONS_FUNCTION, FOUR_OPTIONS_REVERSE),
        migrations.RunSQL(VOTE_VALIDATION_FUNCTION, VOTE_VALIDATION_REVERSE),
    ]
