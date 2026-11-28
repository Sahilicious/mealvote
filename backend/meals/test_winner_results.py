from datetime import timedelta

from django.db import transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Canteen, CanteenMembership, DailyMenu, Dish, MenuOption, User, Vote


class WinnerResultsApiTests(TestCase):
    def setUp(self):
        self.owner = self.make_user("winner-owner", User.Role.CANTEEN_OWNER)
        self.other_owner = self.make_user("other-owner", User.Role.CANTEEN_OWNER)
        self.chef = self.make_user("winner-chef", User.Role.CHEF)
        self.unassigned_chef = self.make_user("unassigned-chef", User.Role.CHEF)
        self.customer = self.make_user("winner-customer", User.Role.CUSTOMER)
        self.admin = self.make_user("winner-admin", User.Role.PLATFORM_ADMIN)
        self.canteen = self.make_canteen("Winner Canteen", self.owner)
        self.other_canteen = self.make_canteen("Other Canteen", self.other_owner)
        CanteenMembership.objects.create(
            user=self.chef, canteen=self.canteen, role=CanteenMembership.Role.CHEF
        )
        self.dishes = [Dish.objects.create(name=f"Winner Dish {n}") for n in range(4)]
        self.menu, self.options = self.make_menu(self.canteen, day_offset=1)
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
            address="1 Results Road",
            owner=owner,
            contact_number="9876543210",
        )

    def make_menu(self, canteen, *, day_offset, status=DailyMenu.Status.OPEN, deadline=None):
        with transaction.atomic():
            menu = DailyMenu.objects.create(
                canteen=canteen,
                menu_date=timezone.localdate() + timedelta(days=day_offset),
                voting_deadline=deadline or timezone.now() + timedelta(hours=1),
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

    def add_votes(self, menu, options, allocations):
        for option_index, customers in allocations.items():
            for customer in customers:
                Vote.objects.create(
                    daily_menu=menu,
                    menu_option=options[option_index],
                    customer=customer,
                )

    def result(self, user, menu=None):
        self.authenticate(user)
        menu = menu or self.menu
        return self.client.get(f"/api/v1/menus/{menu.pk}/votes/results/")

    def test_clear_winner_and_total_counts_are_determined_from_votes(self):
        voters = [self.customer] + [
            self.make_user(f"clear-voter-{n}", User.Role.CUSTOMER) for n in range(1, 4)
        ]
        self.add_votes(self.menu, self.options, {0: voters[:3], 1: [voters[3]]})

        response = self.result(self.owner)

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["winner_status"], "winner")
        self.assertEqual([item["option_id"] for item in response.data["winning_options"]], [self.options[0].pk])
        self.assertEqual(response.data["total_vote_count"], 4)
        self.assertEqual([item["vote_count"] for item in response.data["options"]], [3, 1, 0, 0])

    def test_tied_highest_options_are_all_returned_in_display_order(self):
        second_customer = self.make_user("tie-customer-2", User.Role.CUSTOMER)
        third_customer = self.make_user("tie-customer-3", User.Role.CUSTOMER)
        self.add_votes(self.menu, self.options, {0: [self.customer], 1: [second_customer], 2: [third_customer]})

        response = self.result(self.owner)

        self.assertEqual(response.data["winner_status"], "tie")
        self.assertEqual(
            [item["option_id"] for item in response.data["winning_options"]],
            [self.options[0].pk, self.options[1].pk, self.options[2].pk],
        )

    def test_menu_without_votes_returns_no_votes_state(self):
        response = self.result(self.owner)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["winner_status"], "no_votes")
        self.assertEqual(response.data["winning_options"], [])
        self.assertEqual(response.data["total_vote_count"], 0)

    def test_customer_results_are_hidden_before_deadline_and_available_after(self):
        early = self.result(self.customer)
        self.assertEqual(early.status_code, 403)

        self.menu.voting_deadline = timezone.now() - timedelta(seconds=1)
        self.menu.save(update_fields=("voting_deadline",))
        late = self.result(self.customer)

        self.assertEqual(late.status_code, 200, late.data)
        self.assertEqual(late.data["voting_status"], "closed")

    def test_assigned_chef_can_filter_dashboard_to_assigned_canteen(self):
        self.make_menu(self.other_canteen, day_offset=2)
        self.authenticate(self.chef)

        response = self.client.get(
            f"/api/v1/chef/menus/results/?canteen_id={self.canteen.pk}&date={self.menu.menu_date.isoformat()}"
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["menu_id"], self.menu.pk)
        self.assertEqual(response.data["results"][0]["menu_status"], DailyMenu.Status.OPEN)

    def test_chef_cannot_access_unassigned_canteen_results(self):
        other_menu, _ = self.make_menu(self.other_canteen, day_offset=3)
        response = self.result(self.unassigned_chef, other_menu)

        self.assertEqual(response.status_code, 403)
        self.authenticate(self.unassigned_chef)
        dashboard = self.client.get(f"/api/v1/chef/menus/results/?canteen_id={self.other_canteen.pk}")
        self.assertEqual(dashboard.data["count"], 0)

    def test_owner_can_view_only_their_own_results(self):
        other_menu, _ = self.make_menu(self.other_canteen, day_offset=3)

        self.assertEqual(self.result(self.owner).status_code, 200)
        self.assertEqual(self.result(self.other_owner, other_menu).status_code, 200)
        self.assertEqual(self.result(self.owner, other_menu).status_code, 403)

    def test_platform_admin_can_view_results_and_dashboard(self):
        menu_response = self.result(self.admin)
        self.authenticate(self.admin)
        dashboard_response = self.client.get("/api/v1/chef/menus/results/")

        self.assertEqual(menu_response.status_code, 200)
        self.assertEqual(dashboard_response.status_code, 200)
        self.assertGreaterEqual(dashboard_response.data["count"], 1)

    def test_draft_menu_does_not_expose_results(self):
        draft, _ = self.make_menu(self.canteen, day_offset=2, status=DailyMenu.Status.DRAFT)

        response = self.result(self.owner, draft)

        self.assertEqual(response.status_code, 404)

    def test_dashboard_rejects_invalid_filters_and_orders_results_deterministically(self):
        next_menu, _ = self.make_menu(self.canteen, day_offset=2)
        self.authenticate(self.chef)

        invalid = self.client.get("/api/v1/chef/menus/results/?date=tomorrow")
        ordered = self.client.get("/api/v1/chef/menus/results/")

        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(
            [item["menu_id"] for item in ordered.data["results"]],
            [next_menu.pk, self.menu.pk],
        )
