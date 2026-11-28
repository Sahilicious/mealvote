from io import StringIO
from datetime import timedelta

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .management.commands.seed_demo_data import DEMO_PASSWORD, DISH_SPECS
from .models import Canteen, CanteenMembership, DailyMenu, Dish, MealFeedback, MenuOption, User, Vote


class SeedDemoDataCommandTests(TestCase):
    def run_seed(self):
        output = StringIO()
        call_command("seed_demo_data", stdout=output)
        return output.getvalue()

    def model_counts(self):
        return {
            "users": User.objects.count(),
            "canteens": Canteen.objects.count(),
            "memberships": CanteenMembership.objects.count(),
            "dishes": Dish.objects.count(),
            "menus": DailyMenu.objects.count(),
            "options": MenuOption.objects.count(),
            "votes": Vote.objects.count(),
            "feedback": MealFeedback.objects.count(),
        }

    @override_settings(MEALVOTE_ALLOW_DEMO_SEED=False)
    def test_demo_seeding_is_disabled_when_not_explicitly_allowed(self):
        with self.assertRaisesMessage(CommandError, "Demo seeding is disabled"):
            call_command("seed_demo_data", stdout=StringIO())
        self.assertFalse(User.objects.exists())

    def test_command_creates_complete_interconnected_demo_dataset(self):
        output = self.run_seed()

        self.assertEqual(User.objects.filter(email__endswith="@mealvote.test").count(), 19)
        self.assertEqual(Canteen.objects.filter(name__startswith="MealVote Demo").count(), 5)
        self.assertEqual(Canteen.objects.filter(name__startswith="MealVote Demo", is_active=True).count(), 4)
        self.assertEqual(CanteenMembership.objects.filter(canteen__name__startswith="MealVote Demo").count(), 10)
        self.assertEqual(Dish.objects.filter(name__in=[name for name, *_ in DISH_SPECS]).count(), 25)
        self.assertEqual(DailyMenu.objects.filter(canteen__name__startswith="MealVote Demo").count(), 24)
        self.assertEqual(MenuOption.objects.filter(daily_menu__canteen__name__startswith="MealVote Demo").count(), 96)
        self.assertEqual(Vote.objects.filter(daily_menu__canteen__name__startswith="MealVote Demo").count(), 31)
        self.assertEqual(MealFeedback.objects.filter(canteen__name__startswith="MealVote Demo").count(), 12)
        self.assertIn("Demo vote changes demonstrated", output)
        self.assertIn("category=breakfast", output)

        for canteen in Canteen.objects.filter(name__startswith="MealVote Demo"):
            self.assertTrue(
                CanteenMembership.objects.filter(
                    canteen=canteen,
                    user=canteen.owner,
                    role=CanteenMembership.Role.OWNER,
                ).exists()
            )
        for menu in DailyMenu.objects.filter(canteen__name__startswith="MealVote Demo"):
            self.assertEqual(menu.options.count(), 4)
            self.assertEqual(menu.options.values("dish_id").distinct().count(), 4)
        for vote in Vote.objects.filter(daily_menu__canteen__name__startswith="MealVote Demo"):
            self.assertEqual(vote.menu_option.daily_menu_id, vote.daily_menu_id)
            self.assertEqual(vote.customer.role, User.Role.CUSTOMER)
        for feedback in MealFeedback.objects.filter(canteen__name__startswith="MealVote Demo"):
            self.assertLess(feedback.meal_date, timezone.localdate())
            self.assertTrue(
                Vote.objects.filter(
                    customer=feedback.customer,
                    daily_menu__canteen=feedback.canteen,
                    daily_menu__menu_date=feedback.meal_date,
                    menu_option__dish=feedback.dish,
                ).exists()
            )

    def test_running_command_twice_is_idempotent(self):
        first_output = self.run_seed()
        counts_after_first = self.model_counts()

        second_output = self.run_seed()

        self.assertEqual(self.model_counts(), counts_after_first)
        self.assertIn("User: created 0", second_output)
        self.assertIn("DailyMenu: created 0", second_output)
        self.assertIn("Vote: created 0", second_output)
        self.assertNotIn("Votes changed", second_output)
        self.assertIn("created 19", first_output)

    def test_seed_does_not_delete_or_modify_unrelated_records(self):
        owner = User.objects.create_user(
            email="existing-owner@example.test",
            password="existing-password",
            full_name="Existing Owner",
            role=User.Role.CANTEEN_OWNER,
        )
        canteen = Canteen.objects.create(
            name="Existing Production Canteen",
            description="Keep this unchanged.",
            address="99 Existing Street",
            owner=owner,
            contact_number="1234567890",
            is_active=False,
        )
        dish = Dish.objects.create(name="Existing House Dish", description="Keep this dish.")

        self.run_seed()

        owner.refresh_from_db()
        canteen.refresh_from_db()
        dish.refresh_from_db()
        self.assertEqual(owner.full_name, "Existing Owner")
        self.assertEqual(canteen.description, "Keep this unchanged.")
        self.assertFalse(canteen.is_active)
        self.assertEqual(dish.description, "Keep this dish.")

    def test_demo_accounts_authenticate_with_the_documented_password(self):
        self.run_seed()
        client = APIClient()

        for account in User.objects.filter(email__endswith="@mealvote.test"):
            with self.subTest(email=account.email):
                response = client.post(
                    "/api/v1/auth/login/",
                    {"email": account.email, "password": DEMO_PASSWORD},
                    format="json",
                )
                self.assertEqual(response.status_code, 200, response.data)
                self.assertEqual(response.data["user"]["role"], account.role)

    def test_customer_can_browse_active_canteens_and_published_menus(self):
        self.run_seed()
        customer = User.objects.get(email="customer8@mealvote.test")
        client = APIClient()
        client.force_authenticate(user=customer)

        canteens = client.get("/api/v1/canteens/")
        first_canteen = Canteen.objects.get(name="MealVote Demo · Cedar Hall")
        menus = client.get(f"/api/v1/canteens/{first_canteen.pk}/menus/")

        self.assertEqual(canteens.status_code, 200)
        self.assertEqual(canteens.data["count"], 4)
        self.assertEqual(menus.status_code, 200)
        self.assertTrue(menus.data["results"])
        self.assertTrue(all(menu["status"] in ("open", "closed") for menu in menus.data["results"]))
        for menu in menus.data["results"]:
            self.assertEqual(len(menu["options"]), 4)

    def test_owner_chef_admin_and_customer_workflows_have_seeded_records(self):
        self.run_seed()
        client = APIClient()
        owner = User.objects.get(email="owner1@mealvote.test")
        chef = User.objects.get(email="chef1@mealvote.test")
        admin = User.objects.get(email="platform-admin@mealvote.test")
        canteen = Canteen.objects.get(name="MealVote Demo · Cedar Hall")
        tomorrow = timezone.localdate() + timedelta(days=1)
        target_menu = DailyMenu.objects.get(canteen=canteen, menu_date=tomorrow)

        client.force_authenticate(user=owner)
        self.assertEqual(client.get(f"/api/v1/canteens/{canteen.pk}/members/").status_code, 200)
        self.assertTrue(client.get(f"/api/v1/menus/{target_menu.pk}/votes/results/").data["total_vote_count"])

        client.force_authenticate(user=chef)
        chef_results = client.get(f"/api/v1/chef/menus/results/?canteen_id={canteen.pk}")
        self.assertEqual(chef_results.status_code, 200)
        self.assertTrue(chef_results.data["count"])
        past_menu = DailyMenu.objects.get(canteen=canteen, menu_date=timezone.localdate() - timedelta(days=1))
        feedback = client.get(f"/api/v1/canteens/{canteen.pk}/feedback/")
        self.assertEqual(feedback.status_code, 200)
        self.assertTrue(feedback.data["count"])
        self.assertEqual(client.get(f"/api/v1/menus/{past_menu.pk}/votes/results/").status_code, 200)

        client.force_authenticate(user=admin)
        self.assertEqual(client.get("/api/v1/canteens/").data["count"], 5)

