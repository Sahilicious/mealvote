import base64

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import Canteen, DailyMenu, Dish, MenuOption, User


@override_settings(FRONTEND_BASE_URL="https://mealvote.example")
class CanteenQrApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            email="qr-owner@example.test", password="secret", full_name="QR Owner", role=User.Role.CANTEEN_OWNER
        )
        self.other_owner = User.objects.create_user(
            email="qr-other@example.test", password="secret", full_name="Other Owner", role=User.Role.CANTEEN_OWNER
        )
        self.customer = User.objects.create_user(email="qr-customer@example.test", password="secret", full_name="Customer")
        self.canteen = Canteen.objects.create(
            name="QR Kitchen", address="1 Food Lane", owner=self.owner, contact_number="9876543210"
        )
        self.other_canteen = Canteen.objects.create(
            name="Other Kitchen", address="2 Food Lane", owner=self.other_owner, contact_number="9876543211"
        )

    def test_owner_can_get_stable_qr_and_downloadable_png(self):
        self.client.force_authenticate(self.owner)
        first = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/qr/")
        second = self.client.get(f"/api/v1/canteens/{self.canteen.pk}/qr/")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data["url"], f"https://mealvote.example/canteens/{self.canteen.pk}")
        self.assertEqual(first.data["url"], second.data["url"])
        image_bytes = base64.b64decode(first.data["image_data_url"].split(",", 1)[1])
        self.assertTrue(image_bytes.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_qr_is_denied_to_other_owner_and_customer(self):
        self.client.force_authenticate(self.other_owner)
        self.assertEqual(self.client.get(f"/api/v1/canteens/{self.canteen.pk}/qr/").status_code, 403)
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.get(f"/api/v1/canteens/{self.canteen.pk}/qr/").status_code, 403)

    def test_public_page_data_is_active_only_and_does_not_expose_owner(self):
        response = self.client.get(f"/api/v1/public/canteens/{self.canteen.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("owner", response.data)
        self.assertNotIn("owner_name", response.data)
        self.other_canteen.is_active = False
        self.other_canteen.save(update_fields=("is_active",))
        self.assertEqual(self.client.get(f"/api/v1/public/canteens/{self.other_canteen.pk}/").status_code, 404)

    def test_public_menu_list_hides_drafts_and_inactive_canteens(self):
        menu = DailyMenu.objects.create(
            canteen=self.canteen, menu_date="2099-01-01", voting_deadline="2098-12-31T12:00:00Z", status=DailyMenu.Status.OPEN
        )
        draft = DailyMenu.objects.create(
            canteen=self.canteen, menu_date="2099-01-02", voting_deadline="2098-12-31T12:00:00Z", status=DailyMenu.Status.DRAFT
        )
        for index in range(4):
            dish = Dish.objects.create(name=f"Dish {index}")
            MenuOption.objects.create(daily_menu=menu, dish=dish, display_order=index + 1)
            draft_dish = Dish.objects.create(name=f"Draft Dish {index}")
            MenuOption.objects.create(daily_menu=draft, dish=draft_dish, display_order=index + 1)
        response = self.client.get(f"/api/v1/public/canteens/{self.canteen.pk}/menus/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.data["results"]], [menu.pk])
        self.canteen.is_active = False
        self.canteen.save(update_fields=("is_active",))
        self.assertEqual(self.client.get(f"/api/v1/public/canteens/{self.canteen.pk}/menus/").status_code, 404)
