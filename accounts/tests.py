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
        user = CustomUser.objects.create_user(
            username="staff", password="password"
        )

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

    def test_only_superusers_can_access_django_admin(self):
        admin = CustomUser.objects.create_user(
            username="admin",
            password="password",
            role=CustomUser.Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.get("/admin/")

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Access denied", status_code=403)

    def test_anonymous_users_cannot_access_django_admin(self):
        response = self.client.get("/admin/")

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Access denied", status_code=403)

    def test_superuser_can_access_django_admin(self):
        superuser = CustomUser.objects.create_superuser(
            username="root",
            password="password",
        )
        self.client.force_login(superuser)

        response = self.client.get("/admin/")

        self.assertEqual(response.status_code, 200)

    def test_admin_can_edit_another_users_username(self):
        admin = CustomUser.objects.create_user(
            username="admin",
            password="password",
            role=CustomUser.Role.ADMIN,
        )
        user = CustomUser.objects.create_user(
            username="old-name",
            password="password",
            role=CustomUser.Role.STAFF,
        )
        self.client.force_login(admin)

        response = self.client.post(
            reverse("user_update", args=[user.pk]),
            {
                "username": "new-name",
                "email": "",
                "first_name": "",
                "last_name": "",
                "role": CustomUser.Role.STAFF,
                "is_active": "on",
                "vendor": "",
            },
        )

        self.assertRedirects(response, reverse("user_list"))
        user.refresh_from_db()
        self.assertEqual(user.username, "new-name")

    def test_admin_cannot_deactivate_superuser(self):
        admin = CustomUser.objects.create_user(
            username="admin",
            password="password",
            role=CustomUser.Role.ADMIN,
        )
        superuser = CustomUser.objects.create_superuser(
            username="root",
            password="password",
        )
        self.client.force_login(admin)

        response = self.client.post(
            reverse("user_update", args=[superuser.pk]),
            {
                "username": "root",
                "email": "",
                "first_name": "",
                "last_name": "",
                "role": CustomUser.Role.ADMIN,
                "vendor": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("is_active", response.context["form"].errors)
        superuser.refresh_from_db()
        self.assertTrue(superuser.is_active)
