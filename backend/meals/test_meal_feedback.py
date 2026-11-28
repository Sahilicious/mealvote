from datetime import timedelta

from django.db import transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Canteen, CanteenMembership, DailyMenu, Dish, MealFeedback, MenuOption, User, Vote


class MealFeedbackApiTests(TestCase):
    def setUp(self):
        self.owner = self.make_user("feedback-owner", User.Role.CANTEEN_OWNER)
        self.other_owner = self.make_user("feedback-other-owner", User.Role.CANTEEN_OWNER)
        self.chef = self.make_user("feedback-chef", User.Role.CHEF)
        self.unassigned_chef = self.make_user("feedback-unassigned-chef", User.Role.CHEF)
        self.customer = self.make_user("feedback-customer", User.Role.CUSTOMER)
        self.other_customer = self.make_user("feedback-other-customer", User.Role.CUSTOMER)
        self.admin = self.make_user("feedback-admin", User.Role.PLATFORM_ADMIN)
        self.canteen = self.make_canteen("Feedback Canteen", self.owner)
        self.other_canteen = self.make_canteen("Other Feedback Canteen", self.other_owner)
        CanteenMembership.objects.create(
            user=self.chef, canteen=self.canteen, role=CanteenMembership.Role.CHEF
        )
        self.dishes = [Dish.objects.create(name=f"Feedback Dish {n}") for n in range(1, 5)]
        self.menu, self.options = self.make_menu(day_offset=-1)
        self.future_menu, self.future_options = self.make_menu(day_offset=1)
        self.client = APIClient()

    def make_user(self, prefix, role):
        return User.objects.create_user(
            email=f"{prefix}@example.test",
            password="not-used",
            full_name=prefix.replace("-", " ").title(),
            role=role,
        )

    def make_canteen(self, name, owner):
        return Canteen.objects.create(
            name=name,
            address="1 Feedback Road",
            owner=owner,
            contact_number="9876543210",
        )

    def make_menu(self, *, day_offset, canteen=None, status=DailyMenu.Status.OPEN):
        canteen = canteen or self.canteen
        with transaction.atomic():
            menu = DailyMenu.objects.create(
                canteen=canteen,
                menu_date=timezone.localdate() + timedelta(days=day_offset),
                voting_deadline=timezone.now() + timedelta(hours=2),
                status=status,
            )
            options = [
                MenuOption.objects.create(
                    daily_menu=menu, dish=dish, display_order=index
                )
                for index, dish in enumerate(self.dishes, start=1)
            ]
        return menu, options

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def cast_vote(self, menu=None, option=None, customer=None):
        menu = menu or self.menu
        option = option or (self.options if menu == self.menu else self.future_options)[0]
        customer = customer or self.customer
        return Vote.objects.create(daily_menu=menu, menu_option=option, customer=customer)

    def submit(self, menu=None, *, option=None, rating=4, comment="Good meal"):
        menu = menu or self.menu
        option = option or (self.options if menu == self.menu else self.future_options)[0]
        return self.client.post(
            f"/api/v1/menus/{menu.pk}/feedback/",
            {"menu_option_id": option.pk, "rating": rating, "comment": comment},
            format="json",
        )

    def test_customer_submits_valid_feedback_without_personal_details(self):
        self.cast_vote()
        self.authenticate(self.customer)

        response = self.submit()

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["rating"], 4)
        self.assertEqual(response.data["dish_id"], self.dishes[0].pk)
        self.assertNotIn("customer", response.data)
        self.assertNotIn("email", response.data)
        self.assertNotIn("full_name", response.data)
        self.assertEqual(MealFeedback.objects.count(), 1)

    def test_rating_outside_existing_one_to_five_scale_is_rejected(self):
        self.cast_vote()
        self.authenticate(self.customer)

        for rating in (0, 6):
            with self.subTest(rating=rating):
                response = self.submit(rating=rating)
                self.assertEqual(response.status_code, 400)
        self.assertEqual(self.submit(comment="x" * 2001).status_code, 400)
        self.assertEqual(MealFeedback.objects.count(), 0)

    def test_feedback_before_menu_meal_date_is_rejected(self):
        self.cast_vote(self.future_menu)
        self.authenticate(self.customer)

        response = self.submit(self.future_menu)

        self.assertEqual(response.status_code, 400)
        self.assertIn("meal date", str(response.data).lower())

    def test_feedback_for_unpublished_menu_is_rejected(self):
        draft, _ = self.make_menu(day_offset=-2, status=DailyMenu.Status.DRAFT)
        self.authenticate(self.customer)

        response = self.submit(draft)

        self.assertEqual(response.status_code, 400)
        self.assertIn("published", str(response.data).lower())

    def test_feedback_requires_a_prior_vote(self):
        self.authenticate(self.customer)

        response = self.submit()

        self.assertEqual(response.status_code, 400)
        self.assertIn("vote", str(response.data).lower())

    def test_feedback_must_match_the_customers_voted_option(self):
        self.cast_vote(option=self.options[0])
        self.authenticate(self.customer)

        response = self.submit(option=self.options[1])

        self.assertEqual(response.status_code, 400)
        self.assertIn("menu_option_id", response.data)

    def test_duplicate_submission_updates_existing_feedback(self):
        self.cast_vote()
        self.authenticate(self.customer)
        created = self.submit(rating=3, comment="Okay")
        updated = self.submit(rating=5, comment="Excellent")

        self.assertEqual(created.status_code, 201)
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(MealFeedback.objects.count(), 1)
        self.assertEqual(updated.data["rating"], 5)
        self.assertEqual(updated.data["comment"], "Excellent")

    def test_customer_can_read_and_patch_only_their_own_feedback(self):
        self.cast_vote()
        self.authenticate(self.customer)
        self.submit()
        own = self.client.get(f"/api/v1/menus/{self.menu.pk}/feedback/me/")
        updated = self.client.patch(
            f"/api/v1/menus/{self.menu.pk}/feedback/",
            {"comment": "Updated comment"},
            format="json",
        )
        self.authenticate(self.other_customer)
        another_customer = self.client.get(f"/api/v1/menus/{self.menu.pk}/feedback/me/")
        cannot_update = self.client.patch(
            f"/api/v1/menus/{self.menu.pk}/feedback/",
            {"rating": 1},
            format="json",
        )

        self.assertEqual(own.status_code, 200)
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["comment"], "Updated comment")
        self.assertEqual(another_customer.status_code, 404)
        self.assertEqual(cannot_update.status_code, 404)
        self.assertEqual(MealFeedback.objects.get().customer, self.customer)

    def test_owner_can_list_only_feedback_for_their_canteen(self):
        self.cast_vote()
        self.authenticate(self.customer)
        self.submit()
        other_menu, other_options = self.make_menu(day_offset=-2, canteen=self.other_canteen)
        self.cast_vote(other_menu, other_options[0], self.other_customer)
        self.submit(other_menu, option=other_options[0])

        self.authenticate(self.owner)
        own_feedback = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/feedback/")
        forbidden = self.client.get(f"/api/v1/canteens/{self.other_canteen.pk}/feedback/")

        self.assertEqual(own_feedback.status_code, 200)
        self.assertEqual(own_feedback.data["count"], 1)
        self.assertEqual(forbidden.status_code, 404)

    def test_assigned_chef_can_filter_feedback_by_date_and_rating(self):
        self.cast_vote()
        self.authenticate(self.customer)
        self.submit(rating=5)
        self.authenticate(self.chef)

        response = self.client.get(
            f"/api/v1/canteens/{self.canteen.pk}/feedback/?date={self.menu.menu_date.isoformat()}&rating=5"
        )
        unassigned = self.client.get(f"/api/v1/canteens/{self.other_canteen.pk}/feedback/")

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["rating"], 5)
        self.assertEqual(unassigned.status_code, 404)

    def test_platform_admin_can_access_canteen_feedback(self):
        self.cast_vote()
        self.authenticate(self.customer)
        self.submit()
        self.authenticate(self.admin)

        response = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/feedback/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    def test_customers_and_unauthenticated_users_cannot_list_feedback(self):
        url = f"/api/v1/canteens/{self.canteen.pk}/feedback/"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.authenticate(self.customer)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, {}, format="json").status_code, 403)

    def test_feedback_list_validates_filters_and_orders_deterministically(self):
        self.cast_vote()
        self.authenticate(self.customer)
        self.submit()
        second_menu, second_options = self.make_menu(day_offset=-2)
        self.cast_vote(second_menu, second_options[0], self.other_customer)
        self.authenticate(self.other_customer)
        self.submit(second_menu, option=second_options[0], rating=3)
        self.authenticate(self.owner)

        invalid_date = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/feedback/?date=yesterday")
        invalid_rating = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/feedback/?rating=8")
        ordered = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/feedback/")

        self.assertEqual(invalid_date.status_code, 400)
        self.assertEqual(invalid_rating.status_code, 400)
        self.assertEqual(
            [row["meal_date"] for row in ordered.data["results"]],
            [self.menu.menu_date.isoformat(), second_menu.menu_date.isoformat()],
        )
