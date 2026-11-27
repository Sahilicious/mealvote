from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

User = get_user_model()
PASSWORD = "MealVote-Valid-Password-742!"


class AuthenticationApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.register_url = "/api/v1/auth/register/"
        self.login_url = "/api/v1/auth/login/"
        self.refresh_url = "/api/v1/auth/token/refresh/"
        self.logout_url = "/api/v1/auth/logout/"
        self.profile_url = "/api/v1/auth/profile/"
        self.password_url = "/api/v1/auth/change-password/"

    def register(self, **overrides):
        payload = {
            "full_name": "Mira Customer",
            "email": "mira@example.test",
            "password": PASSWORD,
            "password_confirm": PASSWORD,
        }
        payload.update(overrides)
        return self.client.post(self.register_url, payload, format="json")

    def login(self, email="mira@example.test", password=PASSWORD):
        return self.client.post(
            self.login_url,
            {"email": email, "password": password},
            format="json",
        )

    def test_customer_registration_hashes_password_and_assigns_role(self):
        response = self.register(email="Mira@Example.Test")

        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email="mira@example.test")
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)

    def test_registration_rejects_frontend_role_assignment(self):
        response = self.register(role=User.Role.PLATFORM_ADMIN)

        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(email="mira@example.test").exists())

    def test_registration_rejects_duplicate_email_case_insensitively(self):
        self.assertEqual(self.register().status_code, 201)
        response = self.register(email="MIRA@EXAMPLE.TEST")

        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)

    def test_registration_validates_email_and_password_confirmation(self):
        invalid_email = self.register(email="not-an-email")
        mismatch = self.register(email="other@example.test", password_confirm="different")

        self.assertEqual(invalid_email.status_code, 400)
        self.assertEqual(mismatch.status_code, 400)

    def test_login_returns_access_refresh_and_user_profile(self):
        self.register()
        response = self.login()

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["role"], User.Role.CUSTOMER)

    def test_login_rejects_wrong_password(self):
        self.register()
        response = self.login(password="wrong-password")

        self.assertEqual(response.status_code, 401)

    def test_refresh_returns_rotated_tokens(self):
        self.register()
        login = self.login()
        response = self.client.post(
            self.refresh_url,
            {"refresh": login.data["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_profile_requires_authentication_and_returns_current_user(self):
        self.assertEqual(self.client.get(self.profile_url).status_code, 401)
        self.register()
        login = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")

        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["email"], "mira@example.test")
        self.assertEqual(response.data["role"], User.Role.CUSTOMER)

    def test_profile_patch_cannot_change_role(self):
        self.register()
        login = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")

        response = self.client.patch(
            self.profile_url,
            {"full_name": "Mira Updated", "role": User.Role.PLATFORM_ADMIN},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["role"], User.Role.CUSTOMER)
        self.assertEqual(response.data["full_name"], "Mira Updated")

    def test_logout_blacklists_refresh_token(self):
        self.register()
        login = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")

        response = self.client.post(
            self.logout_url,
            {"refresh": login.data["refresh"]},
            format="json",
        )
        refresh_response = self.client.post(
            self.refresh_url,
            {"refresh": login.data["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, 205)
        self.assertEqual(refresh_response.status_code, 401)

    def test_change_password_checks_old_password_and_revokes_refresh_tokens(self):
        self.register()
        login = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")

        response = self.client.post(
            self.password_url,
            {"old_password": PASSWORD, "new_password": "MealVote-New-Password-963!"},
            format="json",
        )

        user = User.objects.get(email="mira@example.test")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(user.check_password("MealVote-New-Password-963!"))
        outstanding = OutstandingToken.objects.filter(user=user)
        self.assertEqual(BlacklistedToken.objects.filter(token__in=outstanding).count(), outstanding.count())

    def test_change_password_rejects_incorrect_old_password(self):
        self.register()
        login = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")

        response = self.client.post(
            self.password_url,
            {"old_password": "incorrect", "new_password": "MealVote-New-Password-963!"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
