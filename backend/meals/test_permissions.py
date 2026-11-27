from django.test import TestCase
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from .models import Canteen, CanteenMembership, User
from .permissions import (
    IsAssignedChef,
    IsCanteenOwner,
    IsCustomer,
    IsPlatformAdmin,
    filter_canteen_queryset,
)


class CanteenAuthorizationTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.owner = User.objects.create_user(
            email="owner@example.test", password="not-used", full_name="Owner",
            role=User.Role.CANTEEN_OWNER,
        )
        self.other_owner = User.objects.create_user(
            email="other@example.test", password="not-used", full_name="Other Owner",
            role=User.Role.CANTEEN_OWNER,
        )
        self.chef = User.objects.create_user(
            email="chef@example.test", password="not-used", full_name="Chef",
            role=User.Role.CHEF,
        )
        self.customer = User.objects.create_user(
            email="customer@example.test", password="not-used", full_name="Customer",
        )
        self.admin = User.objects.create_superuser(
            email="admin@example.test", password="not-used", full_name="Admin",
        )
        self.canteen = Canteen.objects.create(
            name="Owner Canteen", address="1 Road", owner=self.owner, contact_number="111",
        )
        self.other_canteen = Canteen.objects.create(
            name="Other Canteen", address="2 Road", owner=self.other_owner, contact_number="222",
        )
        CanteenMembership.objects.create(
            user=self.chef, canteen=self.canteen, role=CanteenMembership.Role.CHEF,
        )

    def request_for(self, user):
        request = Request(self.factory.get("/"))
        request.user = user
        return request

    def test_owner_can_access_only_owned_canteen(self):
        permission = IsCanteenOwner()
        request = self.request_for(self.owner)

        self.assertTrue(permission.has_permission(request, None))
        self.assertTrue(permission.has_object_permission(request, None, self.canteen))
        self.assertFalse(permission.has_object_permission(request, None, self.other_canteen))

    def test_chef_can_access_only_assigned_canteen(self):
        permission = IsAssignedChef()
        request = self.request_for(self.chef)

        self.assertTrue(permission.has_permission(request, None))
        self.assertTrue(permission.has_object_permission(request, None, self.canteen))
        self.assertFalse(permission.has_object_permission(request, None, self.other_canteen))

    def test_customers_are_denied_owner_and_chef_permissions(self):
        request = self.request_for(self.customer)

        self.assertFalse(IsCanteenOwner().has_permission(request, None))
        self.assertFalse(IsAssignedChef().has_permission(request, None))
        self.assertTrue(IsCustomer().has_permission(request, None))

    def test_platform_admin_has_platform_scope(self):
        request = self.request_for(self.admin)

        self.assertTrue(IsPlatformAdmin().has_permission(request, None))
        self.assertTrue(IsCanteenOwner().has_object_permission(request, None, self.other_canteen))
        self.assertTrue(IsAssignedChef().has_object_permission(request, None, self.other_canteen))

    def test_list_querysets_are_filtered_by_owner_and_chef_assignment(self):
        owner_canteens = filter_canteen_queryset(Canteen.objects.all(), self.owner)
        chef_canteens = filter_canteen_queryset(Canteen.objects.all(), self.chef)
        customer_canteens = filter_canteen_queryset(Canteen.objects.all(), self.customer)

        self.assertEqual(list(owner_canteens), [self.canteen])
        self.assertEqual(list(chef_canteens), [self.canteen])
        self.assertFalse(customer_canteens.exists())
