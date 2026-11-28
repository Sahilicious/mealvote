from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Canteen, CanteenMembership, DailyMenu, Dish, MenuOption, User


class DailyMenuManagementApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            email="menu-owner@example.test",
            password="not-used",
            full_name="Menu Owner",
            role=User.Role.CANTEEN_OWNER,
        )
        self.other_owner = User.objects.create_user(
            email="second-owner@example.test",
            password="not-used",
            full_name="Second Owner",
            role=User.Role.CANTEEN_OWNER,
        )
        self.chef = User.objects.create_user(
            email="menu-chef@example.test",
            password="not-used",
            full_name="Menu Chef",
            role=User.Role.CHEF,
        )
        self.customer = User.objects.create_user(
            email="menu-customer@example.test",
            password="not-used",
            full_name="Menu Customer",
        )
        self.admin = User.objects.create_superuser(
            email="menu-admin@example.test",
            password="not-used",
            full_name="Menu Admin",
        )
        self.canteen = Canteen.objects.create(
            name="Menu Test Canteen",
            address="1 Menu Road",
            owner=self.owner,
            contact_number="9876543210",
        )
        self.other_canteen = Canteen.objects.create(
            name="Other Menu Canteen",
            address="2 Menu Road",
            owner=self.other_owner,
            contact_number="9876543211",
        )
        self.dishes = [Dish.objects.create(name=f"Menu Dish {n}") for n in range(1, 6)]
        CanteenMembership.objects.create(
            canteen=self.canteen,
            user=self.owner,
            role=CanteenMembership.Role.OWNER,
        )
        CanteenMembership.objects.create(
            canteen=self.canteen,
            user=self.chef,
            role=CanteenMembership.Role.CHEF,
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def payload(self, *, menu_date=None, dish_ids=None):
        return {
            "menu_date": (menu_date or timezone.localdate() + timedelta(days=1)).isoformat(),
            "voting_deadline": (timezone.now() + timedelta(days=1)).isoformat(),
            "options": dish_ids or [dish.pk for dish in self.dishes[:4]],
        }

    def create_menu(self, *, canteen=None, menu_date=None, dishes=None, actor=None):
        self.authenticate(actor or self.owner)
        response = self.client.post(
            f"/api/v1/canteens/{(canteen or self.canteen).pk}/menus/",
            self.payload(menu_date=menu_date, dish_ids=dishes),
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response.data

    def test_owner_creates_draft_menu_with_four_ordered_options(self):
        result = self.create_menu()

        self.assertEqual(result["status"], DailyMenu.Status.DRAFT)
        self.assertEqual(len(result["options"]), 4)
        self.assertEqual([option["display_order"] for option in result["options"]], [1, 2, 3, 4])
        self.assertEqual(
            list(MenuOption.objects.filter(daily_menu_id=result["id"]).values_list("dish_id", flat=True)),
            [dish.pk for dish in self.dishes[:4]],
        )

    def test_menu_rejects_fewer_or_more_than_four_options(self):
        self.authenticate(self.owner)
        url = f"/api/v1/canteens/{self.canteen.pk}/menus/"
        fewer = self.client.post(url, self.payload(dish_ids=[dish.pk for dish in self.dishes[:3]]), format="json")
        more = self.client.post(url, self.payload(dish_ids=[dish.pk for dish in self.dishes]), format="json")

        self.assertEqual(fewer.status_code, 400)
        self.assertIn("options", fewer.data)
        self.assertEqual(more.status_code, 400)
        self.assertIn("options", more.data)
        self.assertFalse(DailyMenu.objects.exists())

    def test_duplicate_or_invalid_dishes_are_rejected(self):
        self.authenticate(self.owner)
        url = f"/api/v1/canteens/{self.canteen.pk}/menus/"
        duplicate_ids = [self.dishes[0].pk, self.dishes[0].pk, self.dishes[1].pk, self.dishes[2].pk]
        duplicate = self.client.post(url, self.payload(dish_ids=duplicate_ids), format="json")
        invalid = self.client.post(url, self.payload(dish_ids=[1_000_000, *[d.pk for d in self.dishes[1:4]]]), format="json")

        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(invalid.status_code, 400)
        self.assertFalse(DailyMenu.objects.exists())

    def test_same_canteen_cannot_have_two_menus_for_one_date(self):
        menu_date = timezone.localdate() + timedelta(days=1)
        self.create_menu(menu_date=menu_date)
        self.authenticate(self.owner)

        response = self.client.post(
            f"/api/v1/canteens/{self.canteen.pk}/menus/",
            self.payload(menu_date=menu_date, dish_ids=[d.pk for d in self.dishes[1:5]]),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("menu_date", response.data)
        self.assertEqual(DailyMenu.objects.count(), 1)

    def test_past_menu_date_is_rejected(self):
        self.authenticate(self.owner)
        response = self.client.post(
            f"/api/v1/canteens/{self.canteen.pk}/menus/",
            self.payload(menu_date=timezone.localdate() - timedelta(days=1)),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("menu_date", response.data)

    def test_unauthenticated_and_customer_users_cannot_create_menus(self):
        url = f"/api/v1/canteens/{self.canteen.pk}/menus/"
        self.assertEqual(self.client.post(url, self.payload(), format="json").status_code, 401)
        self.authenticate(self.customer)
        self.assertEqual(self.client.post(url, self.payload(), format="json").status_code, 403)

    def test_owner_cannot_manage_another_owners_menu(self):
        menu = self.create_menu(canteen=self.other_canteen, actor=self.other_owner)
        self.authenticate(self.owner)

        update = self.client.patch(
            f"/api/v1/menus/{menu['id']}/",
            {"menu_date": (timezone.localdate() + timedelta(days=2)).isoformat()},
            format="json",
        )
        delete = self.client.delete(f"/api/v1/menus/{menu['id']}/")
        publish = self.client.post(f"/api/v1/menus/{menu['id']}/publish/")

        self.assertEqual(update.status_code, 404)
        self.assertEqual(delete.status_code, 404)
        self.assertEqual(publish.status_code, 404)
        self.assertTrue(DailyMenu.objects.filter(pk=menu["id"]).exists())

    def test_customers_cannot_see_draft_menus(self):
        menu = self.create_menu()
        self.authenticate(self.chef)
        self.assertEqual(self.client.get(f"/api/v1/menus/{menu['id']}/").status_code, 200)
        self.authenticate(self.customer)

        detail = self.client.get(f"/api/v1/menus/{menu['id']}/")
        listing = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/menus/")

        self.assertEqual(detail.status_code, 404)
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data["count"], 0)

    def test_published_menus_are_visible_to_customers_and_chef(self):
        menu = self.create_menu()
        self.authenticate(self.owner)
        published = self.client.post(f"/api/v1/menus/{menu['id']}/publish/")
        self.assertEqual(published.status_code, 200)
        self.assertEqual(published.data["status"], DailyMenu.Status.OPEN)

        self.authenticate(self.customer)
        customer_detail = self.client.get(f"/api/v1/menus/{menu['id']}/")
        customer_list = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/menus/")
        self.assertEqual(customer_detail.status_code, 200)
        self.assertEqual(customer_list.data["count"], 1)

        self.authenticate(self.chef)
        chef_detail = self.client.get(f"/api/v1/menus/{menu['id']}/")
        self.assertEqual(chef_detail.status_code, 200)

    def test_customers_cannot_view_published_menus_for_inactive_canteens(self):
        menu = self.create_menu()
        self.authenticate(self.owner)
        self.client.post(f"/api/v1/menus/{menu['id']}/publish/")
        self.canteen.is_active = False
        self.canteen.save(update_fields=("is_active",))
        self.authenticate(self.customer)

        response = self.client.get(f"/api/v1/menus/{menu['id']}/")

        self.assertEqual(response.status_code, 404)

    def test_owner_can_update_draft_menu_and_date_filter_is_supported(self):
        menu = self.create_menu()
        new_date = timezone.localdate() + timedelta(days=3)
        self.authenticate(self.owner)

        updated = self.client.patch(
            f"/api/v1/menus/{menu['id']}/",
            {"menu_date": new_date.isoformat(), "options": [d.pk for d in self.dishes[1:5]]},
            format="json",
        )
        filtered = self.client.get(
            f"/api/v1/canteens/{self.canteen.pk}/menus/?date={new_date.isoformat()}"
        )
        bad_filter = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/menus/?date=tomorrow")

        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data["menu_date"], new_date.isoformat())
        self.assertEqual(filtered.data["count"], 1)
        self.assertEqual(bad_filter.status_code, 400)

    def test_published_menu_cannot_be_updated_or_deleted(self):
        menu = self.create_menu()
        self.authenticate(self.owner)
        self.client.post(f"/api/v1/menus/{menu['id']}/publish/")

        update = self.client.patch(
            f"/api/v1/menus/{menu['id']}/",
            {"menu_date": (timezone.localdate() + timedelta(days=2)).isoformat()},
            format="json",
        )
        delete = self.client.delete(f"/api/v1/menus/{menu['id']}/")

        self.assertEqual(update.status_code, 409)
        self.assertEqual(delete.status_code, 409)

    def test_owner_can_delete_draft_and_platform_admin_can_manage_any_canteen(self):
        menu = self.create_menu()
        self.authenticate(self.owner)
        deleted = self.client.delete(f"/api/v1/menus/{menu['id']}/")
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(DailyMenu.objects.filter(pk=menu["id"]).exists())

        admin_menu = self.create_menu(canteen=self.other_canteen, actor=self.admin)
        admin_publish = self.client.post(f"/api/v1/menus/{admin_menu['id']}/publish/")
        self.assertEqual(admin_publish.status_code, 200)
