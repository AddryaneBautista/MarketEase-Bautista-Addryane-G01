from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser


class AccountAccessTests(TestCase):
    def test_user_defaults_and_email_match_sdd(self):
        user = CustomUser(username="vendor-one", email=None)
        user.set_password("password")
        user.save()
        another_user = CustomUser(username="vendor-two", email=None)
        another_user.set_password("password")
        another_user.save()

        self.assertEqual(user.role, CustomUser.Role.STAFF)
        self.assertIsNone(user.email)
        self.assertIsNone(another_user.email)
        self.assertNotIn("email", CustomUser.REQUIRED_FIELDS)

    def test_role_is_constrained_in_database(self):
        user = CustomUser.objects.create_user(username="staff", password="password")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CustomUser.objects.filter(pk=user.pk).update(role="INVALID")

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
