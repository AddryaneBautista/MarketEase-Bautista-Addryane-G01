from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser


class AccountAccessTests(TestCase):
    def test_public_signup_route_is_removed(self):
        response = self.client.get("/accounts/signup/")

        self.assertEqual(response.status_code, 404)

    def test_admin_can_still_open_user_creation(self):
        admin = CustomUser.objects.create_user(
            username="admin",
            email="admin@example.com",
            password="password",
            role=CustomUser.Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.get(reverse("user_create"))

        self.assertEqual(response.status_code, 200)
