from datetime import date, timedelta

from django.db import IntegrityError, transaction
from django.test import TransactionTestCase
from django.utils import timezone

from .models import (
    Canteen,
    CanteenMembership,
    DailyMenu,
    Dish,
    MealFeedback,
    MenuOption,
    User,
    Vote,
)


class MealVoteConstraintTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@example.test",
            password="a-test-password",
            full_name="Canteen Owner",
            role=User.Role.CANTEEN_OWNER,
        )
        self.customer = User.objects.create_user(
            email="customer@example.test",
            password="a-test-password",
            full_name="Meal Customer",
        )
        self.canteen = Canteen.objects.create(
            name="Main Canteen",
            address="1 Campus Road",
            owner=self.owner,
            contact_number="5550100",
        )
        self.dishes = [
            Dish.objects.create(name=f"Dish {index}") for index in range(1, 7)
        ]
        self.menu, self.options = self.create_menu()

    def create_menu(self, *, option_count=4, deadline=None, menu_date=None, canteen=None):
        canteen = canteen or self.canteen
        menu_date = menu_date or date(2030, 1, 2)
        with transaction.atomic():
            menu = DailyMenu.objects.create(
                canteen=canteen,
                menu_date=menu_date,
                voting_deadline=deadline or timezone.now() + timedelta(hours=1),
                status=DailyMenu.Status.OPEN,
            )
            options = [
                MenuOption.objects.create(
                    daily_menu=menu,
                    dish=self.dishes[index],
                    display_order=index + 1,
                )
                for index in range(option_count)
            ]
        return menu, options

    def test_daily_menu_must_have_exactly_four_options_at_commit(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                menu = DailyMenu.objects.create(
                    canteen=self.canteen,
                    menu_date=date(2030, 1, 3),
                    voting_deadline=timezone.now() + timedelta(hours=1),
                )
                for index in range(3):
                    MenuOption.objects.create(
                        daily_menu=menu,
                        dish=self.dishes[index],
                        display_order=index + 1,
                    )

    def test_option_order_is_limited_to_four_slots(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                MenuOption.objects.create(
                    daily_menu=self.menu,
                    dish=self.dishes[4],
                    display_order=5,
                )

    def test_same_dish_cannot_be_added_twice_to_menu(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.options[3].delete()
                MenuOption.objects.create(
                    daily_menu=self.menu,
                    dish=self.options[0].dish,
                    display_order=4,
                )

    def test_menu_option_display_order_must_be_unique(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.options[3].delete()
                MenuOption.objects.create(
                    daily_menu=self.menu,
                    dish=self.dishes[4],
                    display_order=self.options[0].display_order,
                )

    def test_customer_can_have_only_one_vote_per_menu(self):
        Vote.objects.create(
            daily_menu=self.menu,
            menu_option=self.options[0],
            customer=self.customer,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Vote.objects.create(
                    daily_menu=self.menu,
                    menu_option=self.options[1],
                    customer=self.customer,
                )

    def test_vote_option_must_belong_to_its_daily_menu(self):
        other_canteen = Canteen.objects.create(
            name="Annex Canteen",
            address="2 Campus Road",
            owner=self.owner,
            contact_number="5550101",
        )
        other_menu, other_options = self.create_menu(
            menu_date=date(2030, 1, 4), canteen=other_canteen
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Vote.objects.create(
                    daily_menu=self.menu,
                    menu_option=other_options[0],
                    customer=self.customer,
                )

    def test_customer_cannot_vote_after_deadline(self):
        late_menu, late_options = self.create_menu(
            menu_date=date(2030, 1, 5),
            deadline=timezone.now() - timedelta(seconds=1),
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Vote.objects.create(
                    daily_menu=late_menu,
                    menu_option=late_options[0],
                    customer=self.customer,
                )

    def test_vote_can_be_changed_before_deadline(self):
        vote = Vote.objects.create(
            daily_menu=self.menu,
            menu_option=self.options[0],
            customer=self.customer,
        )
        vote.menu_option = self.options[1]
        vote.save(update_fields=("menu_option", "updated_at"))
        vote.refresh_from_db()
        self.assertEqual(vote.menu_option_id, self.options[1].id)

    def test_feedback_rating_must_be_between_one_and_five(self):
        for rating in (0, 6):
            with self.subTest(rating=rating), self.assertRaises(IntegrityError):
                with transaction.atomic():
                    MealFeedback.objects.create(
                        canteen=self.canteen,
                        dish=self.dishes[0],
                        customer=self.customer,
                        rating=rating,
                        meal_date=date(2030, 1, 2),
                    )

    def test_customer_can_rate_dish_once_per_meal_date(self):
        MealFeedback.objects.create(
            canteen=self.canteen,
            dish=self.dishes[0],
            customer=self.customer,
            rating=4,
            meal_date=date(2030, 1, 2),
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                MealFeedback.objects.create(
                    canteen=self.canteen,
                    dish=self.dishes[0],
                    customer=self.customer,
                    rating=5,
                    meal_date=date(2030, 1, 2),
                )

    def test_membership_is_unique_per_user_and_canteen(self):
        CanteenMembership.objects.create(user=self.customer, canteen=self.canteen)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CanteenMembership.objects.create(user=self.customer, canteen=self.canteen)

    def test_canteen_has_only_one_menu_per_date(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DailyMenu.objects.create(
                    canteen=self.canteen,
                    menu_date=self.menu.menu_date,
                    voting_deadline=timezone.now() + timedelta(hours=1),
                )

