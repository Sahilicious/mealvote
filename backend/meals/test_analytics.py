from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Canteen, CanteenMembership, DailyMenu, Dish, MealFeedback, MenuOption, User, Vote


class CanteenAnalyticsApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = self.make_user("analytics-owner@example.test", User.Role.CANTEEN_OWNER)
        self.other_owner = self.make_user("analytics-other@example.test", User.Role.CANTEEN_OWNER)
        self.chef = self.make_user("analytics-chef@example.test", User.Role.CHEF)
        self.unassigned_chef = self.make_user("analytics-unassigned@example.test", User.Role.CHEF)
        self.customer = self.make_user("analytics-customer@example.test", User.Role.CUSTOMER)
        self.admin = User.objects.create_superuser(
            email="analytics-admin@example.test", password="password", full_name="Analytics Admin"
        )
        self.canteen = Canteen.objects.create(
            name="Analytics Hall", address="1 Data Road", owner=self.owner, contact_number="9876543210"
        )
        self.other_canteen = Canteen.objects.create(
            name="Private Hall", address="2 Data Road", owner=self.other_owner, contact_number="9876543211"
        )
        CanteenMembership.objects.create(
            user=self.chef, canteen=self.canteen, role=CanteenMembership.Role.CHEF
        )
        self.dishes = [
            Dish.objects.create(name=f"Analytics Dish {index}", category="lunch")
            for index in range(4)
        ]

    def make_user(self, email, role):
        return User.objects.create_user(email=email, password="password", full_name="Analytics User", role=role)

    def make_menu(self, meal_date, *, status=DailyMenu.Status.CLOSED, voting_deadline=None, dishes=None):
        menu = DailyMenu.objects.create(
            canteen=self.canteen,
            menu_date=meal_date,
            voting_deadline=voting_deadline or timezone.now() - timedelta(hours=1),
            status=status,
        )
        options = [
            MenuOption.objects.create(
                daily_menu=menu, dish=dish, display_order=position
            )
            for position, dish in enumerate(dishes or self.dishes, start=1)
        ]
        return menu, options

    def add_votes(self, menu, option, count, prefix):
        menu.voting_deadline = timezone.now() + timedelta(hours=1)
        menu.save(update_fields=("voting_deadline",))
        for index in range(count):
            customer = self.make_user(f"{prefix}-{index}@example.test", User.Role.CUSTOMER)
            Vote.objects.create(daily_menu=menu, menu_option=option, customer=customer)
        menu.voting_deadline = timezone.now() - timedelta(hours=1)
        menu.save(update_fields=("voting_deadline",))

    def get_analytics(self, user, **params):
        self.client.force_authenticate(user=user)
        return self.client.get(f"/api/v1/canteens/{self.canteen.pk}/analytics/", params)

    def test_owner_gets_aggregate_vote_rating_and_winner_analytics_without_personal_data(self):
        meal_date = timezone.localdate() - timedelta(days=2)
        menu, options = self.make_menu(meal_date)
        self.add_votes(menu, options[0], 3, "aggregate-voter")
        self.add_votes(menu, options[1], 1, "aggregate-voter-b")
        MealFeedback.objects.create(
            canteen=self.canteen, dish=self.dishes[0], customer=self.customer,
            rating=5, comment="Great", meal_date=meal_date,
        )

        response = self.get_analytics(self.owner)

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["historical_votes_by_date"], [{"date": meal_date.isoformat(), "vote_count": 4}])
        self.assertEqual(response.data["average_voting_participation"], 4)
        self.assertEqual(response.data["popular_dishes"][0]["dish_id"], self.dishes[0].pk)
        self.assertEqual(response.data["customer_satisfaction"], {"average_rating": 5.0, "rating_count": 1})
        serialized = str(response.data).lower()
        self.assertNotIn("aggregate-voter", serialized)
        self.assertNotIn("email", response.data)

    def test_date_dish_and_menu_filters_are_applied(self):
        target_date = timezone.localdate() - timedelta(days=3)
        menu, options = self.make_menu(target_date)
        self.add_votes(menu, options[2], 2, "filtered-voter")

        response = self.get_analytics(
            self.owner,
            start_date=target_date.isoformat(),
            end_date=target_date.isoformat(),
            dish_id=self.dishes[2].pk,
            menu_id=menu.pk,
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["popular_dishes"][0]["dish_id"], self.dishes[2].pk)
        self.assertEqual(response.data["popular_dishes"][0]["vote_count"], 2)
        self.assertEqual(len(response.data["recent_option_distribution"]), 1)

    def test_insufficient_and_missing_history_have_transparent_estimate_quality(self):
        target_date = timezone.localdate() + timedelta(days=3)
        self.make_menu(target_date, status=DailyMenu.Status.OPEN, voting_deadline=timezone.now() + timedelta(hours=2))

        response = self.get_analytics(self.owner)

        self.assertEqual(response.status_code, 200, response.data)
        target = next(item for item in response.data["demand_estimates"] if item["menu_date"] == target_date.isoformat())
        option = next(item for item in target["options"] if item["dish_id"] == self.dishes[0].pk)
        self.assertEqual(option["estimated_votes"], 0)
        self.assertEqual(option["confidence"], "none")
        self.assertEqual(option["same_dish_history_count"], 0)

    def test_dish_with_historical_menu_but_no_votes_gets_zero_low_confidence_estimate(self):
        target_date = timezone.localdate() + timedelta(days=4)
        self.make_menu(timezone.localdate() - timedelta(days=2))
        self.make_menu(target_date, status=DailyMenu.Status.OPEN, voting_deadline=timezone.now() + timedelta(hours=2))

        response = self.get_analytics(self.owner)

        target = next(item for item in response.data["demand_estimates"] if item["menu_date"] == target_date.isoformat())
        option = next(item for item in target["options"] if item["dish_id"] == self.dishes[0].pk)
        self.assertEqual(option["same_dish_history_count"], 1)
        self.assertEqual(option["estimated_votes"], 0)
        self.assertEqual(option["confidence"], "low")

    def test_estimate_uses_only_completed_prior_same_dish_menus_and_excludes_future_dates(self):
        today = timezone.localdate()
        target_date = today + timedelta(days=4)
        old_date = today - timedelta(days=5)
        future_date = target_date + timedelta(days=3)
        prior, prior_options = self.make_menu(old_date)
        self.add_votes(prior, prior_options[0], 4, "prior-signal")
        self.make_menu(target_date, status=DailyMenu.Status.OPEN, voting_deadline=timezone.now() + timedelta(hours=2))
        later, later_options = self.make_menu(future_date)
        self.add_votes(later, later_options[0], 40, "later-signal")

        response = self.get_analytics(self.owner)

        target = next(item for item in response.data["demand_estimates"] if item["menu_date"] == target_date.isoformat())
        option = next(item for item in target["options"] if item["dish_id"] == self.dishes[0].pk)
        self.assertEqual(option["same_dish_history_count"], 1)
        self.assertNotEqual(option["estimated_votes"], 40)
        self.assertEqual(option["confidence"], "low")
        self.assertFalse(any(item["date"] == future_date.isoformat() for item in response.data["historical_votes_by_date"]))

    def test_backtest_never_uses_votes_from_after_target_menu_date(self):
        today = timezone.localdate()
        first_date = today - timedelta(days=12)
        target_date = today - timedelta(days=8)
        after_date = today - timedelta(days=4)
        first, first_options = self.make_menu(first_date)
        self.add_votes(first, first_options[0], 2, "backtest-before")
        target, target_options = self.make_menu(target_date)
        self.add_votes(target, target_options[0], 3, "backtest-target")
        after, after_options = self.make_menu(after_date)
        self.add_votes(after, after_options[0], 25, "backtest-after")

        response = self.get_analytics(self.owner, menu_id=target.pk)

        self.assertEqual(response.status_code, 200, response.data)
        backtest = response.data["estimate_vs_actual"][0]
        target_option = next(item for item in backtest["options"] if item["dish_id"] == self.dishes[0].pk)
        self.assertEqual(target_option["actual_votes"], 3)
        self.assertAlmostEqual(target_option["estimated_votes"], 0.86, places=2)

    def test_zero_vote_menus_and_empty_rating_data_are_supported(self):
        menu_date = timezone.localdate() - timedelta(days=1)
        self.make_menu(menu_date)
        response = self.get_analytics(self.owner)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["historical_votes_by_date"][0]["vote_count"], 0)
        self.assertIsNone(response.data["customer_satisfaction"]["average_rating"])
        self.assertEqual(response.data["customer_satisfaction"]["rating_count"], 0)

    def test_owner_chef_admin_access_and_other_roles_are_scoped(self):
        self.assertEqual(self.get_analytics(self.owner).status_code, 200)
        self.assertEqual(self.get_analytics(self.chef).status_code, 200)
        self.assertEqual(self.get_analytics(self.admin).status_code, 200)
        self.assertEqual(self.get_analytics(self.unassigned_chef).status_code, 403)
        self.assertEqual(self.get_analytics(self.other_owner).status_code, 403)
        self.assertEqual(self.get_analytics(self.customer).status_code, 403)

    def test_menu_filter_cannot_reference_another_canteen(self):
        foreign = DailyMenu.objects.create(
            canteen=self.other_canteen,
            menu_date=timezone.localdate() - timedelta(days=1),
            voting_deadline=timezone.now() - timedelta(hours=1),
            status=DailyMenu.Status.CLOSED,
        )
        for position, dish in enumerate(self.dishes, start=1):
            MenuOption.objects.create(daily_menu=foreign, dish=dish, display_order=position)
        self.client.force_authenticate(self.owner)
        response = self.client.get(
            f"/api/v1/canteens/{self.canteen.pk}/analytics/", {"menu_id": foreign.pk}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("menu_id", response.data)

    def test_invalid_date_filter_is_rejected(self):
        response = self.get_analytics(self.owner, start_date="2026-12-01", end_date="2026-11-01")
        self.assertEqual(response.status_code, 400)
        self.assertIn("end_date", response.data)
