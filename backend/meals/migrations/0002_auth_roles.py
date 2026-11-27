import django.db.models.functions.text
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [("meals", "0001_initial")]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[
                    ("platform_admin", "Platform administrator"),
                    ("customer", "Customer"),
                    ("canteen_owner", "Canteen owner"),
                    ("chef", "Chef"),
                ],
                default="customer",
                max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name="canteenmembership",
            name="role",
            field=models.CharField(
                choices=[
                    ("owner", "Owner"),
                    ("manager", "Manager"),
                    ("chef", "Chef"),
                    ("staff", "Staff"),
                ],
                default="staff",
                max_length=12,
            ),
        ),
        migrations.RemoveConstraint(model_name="user", name="user_role_is_valid"),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(
                condition=Q(role__in=("platform_admin", "customer", "canteen_owner", "chef")),
                name="user_role_is_valid",
            ),
        ),
        migrations.RemoveConstraint(
            model_name="canteenmembership", name="canteen_membership_role_valid"
        ),
        migrations.AddConstraint(
            model_name="canteenmembership",
            constraint=models.CheckConstraint(
                condition=Q(role__in=("owner", "manager", "chef", "staff")),
                name="canteen_membership_role_valid",
            ),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.UniqueConstraint(
                django.db.models.functions.text.Lower("email"), name="uniq_user_email_ci"
            ),
        ),
    ]
