from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.db import close_old_connections, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Canteen, DailyMenu, Dish, MenuOption, User, Vote


class VotingApiTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="vote-owner@example.test",
            password="not-used",
            full_name="Vote Owner",
            role=User.Role.CANTEEN_OWNER,
        )
        self.customer = User.objects.create_user(
            email="voter@example.test",
            password="not-used",
            full_name="Voter One",
        )
        self.other_customer = User.objects.create_user(
            email="other-voter@example.test",
            password="not-used",
            full_name="Voter Two",
        )
        self.chef = User.objects.create_user(
            email="vote-chef@example.test",
            password="not-used",
            full_name="Vote Chef",
            role=User.Role.CHEF,
        )
        self.canteen = Canteen.objects.create(
            name="Voting Canteen",
            address="1 Voting Road",
            owner=self.owner,
            contact_number="9876543210",
        )
        self.dishes = [Dish.objects.create(name=f"Voting Dish {n}") for n in range(1, 9)]
        self.menu, self.options = self.create_menu()
        self.other_menu, self.other_options = self.create_menu(day_offset=2)
        self.client = APIClient()

    def create_menu(self, *, status=DailyMenu.Status.OPEN, day_offset=1):
        with transaction.atomic():
            menu = DailyMenu.objects.create(
                canteen=self.canteen,
                menu_date=timezone.localdate() + timedelta(days=day_offset),
                voting_deadline=timezone.now() + timedelta(hours=2),
                status=status,
            )
            options = [
                MenuOption.objects.create(
                    daily_menu=menu,
                    dish=self.dishes[((day_offset - 1) * 4 + index) % len(self.dishes)],
                    display_order=index + 1,
                )
                for index in range(4)
            ]
        return menu, options

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def cast(self, menu=None, option=None):
        menu = menu or self.menu
        option = option or self.options[0]
        return self.client.post(
            f"/api/v1/menus/{menu.pk}/votes/",
            {"menu_option_id": option.pk},
            format="json",
        )

    def test_customer_casts_a_valid_vote(self):
        self.authenticate(self.customer)

        response = self.cast()

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["menu_option_id"], self.options[0].pk)
        self.assertEqual(Vote.objects.filter(daily_menu=self.menu, customer=self.customer).count(), 1)

    def test_customer_changes_vote_before_deadline(self):
        self.authenticate(self.customer)
        self.cast(option=self.options[0])

        response = self.cast(option=self.options[1])

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["menu_option_id"], self.options[1].pk)
        self.assertEqual(Vote.objects.filter(daily_menu=self.menu, customer=self.customer).count(), 1)

    def test_repeated_vote_does_not_create_a_second_active_vote(self):
        self.authenticate(self.customer)
        self.cast(option=self.options[0])
        repeated = self.cast(option=self.options[0])
        changed = self.cast(option=self.options[2])

        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(Vote.objects.filter(daily_menu=self.menu, customer=self.customer).count(), 1)

    def test_voting_after_deadline_is_rejected(self):
        self.menu.voting_deadline = timezone.now() - timedelta(seconds=1)
        self.menu.save(update_fields=("voting_deadline",))
        self.authenticate(self.customer)

        response = self.cast()

        self.assertEqual(response.status_code, 400)
        self.assertIn("menu", response.data)
        self.assertFalse(Vote.objects.filter(daily_menu=self.menu).exists())

    def test_vote_on_draft_menu_is_rejected(self):
        draft, options = self.create_menu(status=DailyMenu.Status.DRAFT, day_offset=3)
        self.authenticate(self.customer)

        response = self.cast(draft, options[0])

        self.assertEqual(response.status_code, 400)
        self.assertIn("menu", response.data)

    def test_vote_on_inactive_canteen_is_rejected(self):
        self.canteen.is_active = False
        self.canteen.save(update_fields=("is_active",))
        self.authenticate(self.customer)

        response = self.cast()

        self.assertEqual(response.status_code, 400)
        self.assertIn("inactive", str(response.data).lower())

    def test_invalid_or_cross_menu_option_is_rejected(self):
        self.authenticate(self.customer)
        invalid = self.client.post(
            f"/api/v1/menus/{self.menu.pk}/votes/",
            {"menu_option_id": 987654321},
            format="json",
        )
        cross_menu = self.cast(option=self.other_options[0])

        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(cross_menu.status_code, 400)
        self.assertIn("menu_option_id", cross_menu.data)
        self.assertFalse(Vote.objects.filter(daily_menu=self.menu).exists())

    def test_only_authenticated_customers_can_vote(self):
        url = f"/api/v1/menus/{self.menu.pk}/votes/"
        self.assertEqual(
            self.client.post(url, {"menu_option_id": self.options[0].pk}, format="json").status_code,
            401,
        )
        self.authenticate(self.owner)
        response = self.client.post(url, {"menu_option_id": self.options[0].pk}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_customer_can_only_retrieve_their_own_vote(self):
        self.authenticate(self.customer)
        self.cast()
        self.assertEqual(self.client.get(f"/api/v1/menus/{self.menu.pk}/votes/me/").status_code, 200)

        self.authenticate(self.other_customer)
        response = self.client.get(f"/api/v1/menus/{self.menu.pk}/votes/me/")

        self.assertEqual(response.status_code, 404)

    def test_results_are_aggregate_only_and_customers_wait_until_deadline(self):
        self.authenticate(self.customer)
        self.cast(option=self.options[0])
        self.authenticate(self.other_customer)
        self.cast(option=self.options[0])
        self.authenticate(self.customer)

        early = self.client.get(f"/api/v1/menus/{self.menu.pk}/votes/results/")
        self.assertEqual(early.status_code, 403)

        self.authenticate(self.owner)
        owner_results = self.client.get(f"/api/v1/menus/{self.menu.pk}/votes/results/")
        self.assertEqual(owner_results.status_code, 200)
        self.assertEqual(owner_results.data["options"][0]["vote_count"], 2)
        self.assertNotIn("customer", str(owner_results.data).lower())

        self.menu.voting_deadline = timezone.now() - timedelta(seconds=1)
        self.menu.save(update_fields=("voting_deadline",))
        self.authenticate(self.customer)
        late_results = self.client.get(f"/api/v1/menus/{self.menu.pk}/votes/results/")

        self.assertEqual(late_results.status_code, 200)
        self.assertEqual(late_results.data["options"][0]["vote_count"], 2)

    def test_totals_reflect_vote_changes_and_include_zero_options(self):
        self.authenticate(self.customer)
        self.cast(option=self.options[0])
        self.cast(option=self.options[1])
        self.authenticate(self.other_customer)
        self.cast(option=self.options[0])
        self.authenticate(self.owner)

        response = self.client.get(f"/api/v1/menus/{self.menu.pk}/votes/results/")

        self.assertEqual(response.status_code, 200)
        counts = [row["vote_count"] for row in response.data["options"]]
        self.assertEqual(counts, [1, 1, 0, 0])


class ConcurrentVotingApiTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.owner = User.objects.create_user(
            email="concurrent-owner@example.test",
            password="not-used",
            full_name="Concurrent Owner",
            role=User.Role.CANTEEN_OWNER,
        )
        self.customer = User.objects.create_user(
            email="concurrent-voter@example.test",
            password="not-used",
            full_name="Concurrent Voter",
        )
        self.canteen = Canteen.objects.create(
            name="Concurrent Canteen",
            address="1 Concurrent Road",
            owner=self.owner,
            contact_number="9876543210",
        )
        with transaction.atomic():
            self.menu = DailyMenu.objects.create(
                canteen=self.canteen,
                menu_date=timezone.localdate() + timedelta(days=1),
                voting_deadline=timezone.now() + timedelta(hours=2),
                status=DailyMenu.Status.OPEN,
            )
            self.options = [
                MenuOption.objects.create(
                    daily_menu=self.menu,
                    dish=Dish.objects.create(name=f"Concurrent Dish {index}"),
                    display_order=index,
                )
                for index in range(1, 5)
            ]

    def test_concurrent_requests_keep_one_vote_per_customer_and_menu(self):
        barrier = Barrier(2)
        menu_id = self.menu.pk
        voter_id = self.customer.pk
        option_ids = [self.options[0].pk, self.options[1].pk]

        def submit(option_id):
            close_old_connections()
            try:
                voter = User.objects.get(pk=voter_id)
                client = APIClient()
                client.force_authenticate(user=voter)
                barrier.wait(timeout=10)
                response = client.post(
                    f"/api/v1/menus/{menu_id}/votes/",
                    {"menu_option_id": option_id},
                    format="json",
                )
                return response.status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(submit, option_ids))

        self.assertCountEqual(responses, [200, 201])
        votes = Vote.objects.filter(daily_menu=self.menu, customer=self.customer)
        self.assertEqual(votes.count(), 1)
        self.assertIn(votes.get().menu_option_id, option_ids)
