from django.test import TestCase
from rest_framework.test import APIClient

from .models import Canteen, CanteenMembership, User


class CanteenManagementApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            email="owner@example.test",
            password="not-used",
            full_name="Owner",
            role=User.Role.CANTEEN_OWNER,
        )
        self.other_owner = User.objects.create_user(
            email="other-owner@example.test",
            password="not-used",
            full_name="Other Owner",
            role=User.Role.CANTEEN_OWNER,
        )
        self.chef = User.objects.create_user(
            email="chef@example.test",
            password="not-used",
            full_name="Chef",
            role=User.Role.CHEF,
        )
        self.customer = User.objects.create_user(
            email="customer@example.test",
            password="not-used",
            full_name="Customer",
        )
        self.admin = User.objects.create_superuser(
            email="admin@example.test",
            password="not-used",
            full_name="Admin",
        )
        self.canteen = Canteen.objects.create(
            name="Green Hall",
            description="Campus dining",
            address="1 Campus Road",
            owner=self.owner,
            contact_number="+91 98765 43210",
        )
        self.other_canteen = Canteen.objects.create(
            name="North Cafe",
            address="2 Campus Road",
            owner=self.other_owner,
            contact_number="9876543210",
        )
        CanteenMembership.objects.create(
            user=self.owner,
            canteen=self.canteen,
            role=CanteenMembership.Role.OWNER,
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def test_only_owners_and_platform_admins_can_create_canteens(self):
        payload = {
            "name": "West Kitchen",
            "description": "Lunch and dinner",
            "address": "3 Campus Road",
            "contact_number": "9876543210",
        }
        self.authenticate(self.customer)
        self.assertEqual(self.client.post("/api/v1/canteens/", payload, format="json").status_code, 403)

        self.authenticate(self.owner)
        response = self.client.post("/api/v1/canteens/", payload, format="json")

        self.assertEqual(response.status_code, 201)
        canteen = Canteen.objects.get(name="West Kitchen")
        self.assertEqual(canteen.owner, self.owner)
        self.assertTrue(
            CanteenMembership.objects.filter(
                canteen=canteen,
                user=self.owner,
                role=CanteenMembership.Role.OWNER,
            ).exists()
        )

    def test_create_validates_required_fields_and_contact_number(self):
        self.authenticate(self.owner)

        missing = self.client.post("/api/v1/canteens/", {"name": "No Address"}, format="json")
        invalid_phone = self.client.post(
            "/api/v1/canteens/",
            {
                "name": "Bad Contact",
                "address": "4 Campus Road",
                "contact_number": "call-me-maybe",
            },
            format="json",
        )

        self.assertEqual(missing.status_code, 400)
        self.assertEqual(invalid_phone.status_code, 400)

    def test_owner_can_update_only_owned_canteen(self):
        self.authenticate(self.owner)

        own_response = self.client.patch(
            f"/api/v1/canteens/{self.canteen.pk}/",
            {"name": "Green Hall Updated"},
            format="json",
        )
        foreign_response = self.client.patch(
            f"/api/v1/canteens/{self.other_canteen.pk}/",
            {"name": "Taken Over"},
            format="json",
        )

        self.assertEqual(own_response.status_code, 200)
        self.assertEqual(foreign_response.status_code, 404)
        self.canteen.refresh_from_db()
        self.other_canteen.refresh_from_db()
        self.assertEqual(self.canteen.name, "Green Hall Updated")
        self.assertEqual(self.other_canteen.name, "North Cafe")

    def test_owner_can_activate_and_deactivate_canteen(self):
        self.authenticate(self.owner)
        url = f"/api/v1/canteens/{self.canteen.pk}/status/"

        deactivate = self.client.patch(url, {"is_active": False}, format="json")
        activate = self.client.patch(url, {"is_active": True}, format="json")

        self.assertEqual(deactivate.status_code, 200)
        self.assertFalse(deactivate.data["is_active"])
        self.assertEqual(activate.status_code, 200)
        self.assertTrue(activate.data["is_active"])

    def test_customer_can_view_only_active_canteens(self):
        self.other_canteen.is_active = False
        self.other_canteen.save(update_fields=("is_active",))
        self.authenticate(self.customer)

        listing = self.client.get("/api/v1/canteens/")
        active_detail = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/")
        inactive_detail = self.client.get(f"/api/v1/canteens/{self.other_canteen.pk}/")

        self.assertEqual(listing.status_code, 200)
        self.assertEqual([row["id"] for row in listing.data["results"]], [self.canteen.pk])
        self.assertEqual(active_detail.status_code, 200)
        self.assertEqual(inactive_detail.status_code, 404)

    def test_list_search_and_pagination(self):
        Canteen.objects.bulk_create(
            [
                Canteen(
                    name=f"Hall {index}",
                    address="5 Campus Road",
                    owner=self.owner,
                    contact_number="9876543210",
                )
                for index in range(21)
            ]
        )
        self.authenticate(self.owner)

        first_page = self.client.get("/api/v1/canteens/")
        searched = self.client.get("/api/v1/canteens/?search=Green")

        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(first_page.data["count"], 22)
        self.assertEqual(len(first_page.data["results"]), 20)
        self.assertEqual(searched.data["count"], 1)
        self.assertEqual(searched.data["results"][0]["name"], "Green Hall")

    def test_chef_must_be_assigned_to_view_canteen_and_can_be_removed(self):
        self.authenticate(self.chef)
        detail_url = f"/api/v1/canteens/{self.canteen.pk}/"
        self.assertEqual(self.client.get(detail_url).status_code, 404)

        self.authenticate(self.owner)
        assigned = self.client.post(
            f"/api/v1/canteens/{self.canteen.pk}/chefs/",
            {"chef_id": self.chef.pk},
            format="json",
        )
        self.assertEqual(assigned.status_code, 201)
        self.assertEqual(assigned.data["role"], CanteenMembership.Role.CHEF)

        self.authenticate(self.chef)
        self.assertEqual(self.client.get(detail_url).status_code, 200)

        self.authenticate(self.owner)
        removed = self.client.delete(
            f"/api/v1/canteens/{self.canteen.pk}/chefs/{self.chef.pk}/"
        )
        self.assertEqual(removed.status_code, 204)
        self.authenticate(self.chef)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

    def test_chef_assignment_routes_reject_the_other_routes_method(self):
        self.authenticate(self.owner)
        base_url = f"/api/v1/canteens/{self.canteen.pk}/chefs/"
        chef_url = f"{base_url}{self.chef.pk}/"

        self.assertEqual(self.client.delete(base_url).status_code, 405)
        self.assertEqual(self.client.post(chef_url, {"chef_id": self.chef.pk}, format="json").status_code, 405)

    def test_cannot_assign_non_chef_and_only_owner_can_manage_members(self):
        self.authenticate(self.owner)
        invalid_assignment = self.client.post(
            f"/api/v1/canteens/{self.canteen.pk}/chefs/",
            {"chef_id": self.customer.pk},
            format="json",
        )
        self.assertEqual(invalid_assignment.status_code, 400)

        self.authenticate(self.customer)
        denied_list = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/members/")
        denied_assignment = self.client.post(
            f"/api/v1/canteens/{self.canteen.pk}/chefs/",
            {"chef_id": self.chef.pk},
            format="json",
        )
        self.assertEqual(denied_list.status_code, 403)
        self.assertEqual(denied_assignment.status_code, 403)

    def test_owner_can_view_paginated_canteen_members(self):
        self.authenticate(self.owner)
        self.client.post(
            f"/api/v1/canteens/{self.canteen.pk}/chefs/",
            {"chef_id": self.chef.pk},
            format="json",
        )

        response = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/members/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(
            {member["role"] for member in response.data["results"]},
            {CanteenMembership.Role.OWNER, CanteenMembership.Role.CHEF},
        )

    def test_platform_admin_can_manage_any_canteen(self):
        self.authenticate(self.admin)

        response = self.client.patch(
            f"/api/v1/canteens/{self.other_canteen.pk}/status/",
            {"is_active": False},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.other_canteen.refresh_from_db()
        self.assertFalse(self.other_canteen.is_active)
