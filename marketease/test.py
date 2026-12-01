from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser

MANAGER_ONLY = [
    "locations:list",
    "stall_types:list",
    "sections:list",
    "stalls:list",
    "vendors:list",
    "inspections:list",
    "violations:list",
    "reports:index",
    "reports:occupancy",
    "reports:payments",
    "reports:inspections",
    "user_list",
]
LOGIN_REQUIRED = MANAGER_ONLY + ["agreements:list", "payments:list", "profile"]


class AccessControlTests(TestCase):
    def setUp(self):
        Role = CustomUser.Role
        self.vendor = CustomUser.objects.create_user(
            "vendor", password="pw", role=Role.VENDOR
        )
        self.staff = CustomUser.objects.create_user(
            "staff", password="pw", role=Role.STAFF
        )

    def test_anonymous_is_redirected_to_login(self):
        for name in LOGIN_REQUIRED:
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(reverse("login")))

    def test_vendor_blocked_from_management_pages(self):
        self.client.force_login(self.vendor)
        for name in MANAGER_ONLY:
            with self.subTest(name=name):
                self.assertEqual(
                    self.client.get(reverse(name)).status_code, 403
                )

    def test_staff_blocked_from_user_management(self):
        self.client.force_login(self.staff)
        self.assertEqual(
            self.client.get(reverse("user_list")).status_code, 403
        )

    def test_vendor_cannot_open_other_role_dashboard(self):
        self.client.force_login(self.vendor)
        self.assertEqual(
            self.client.get(reverse("dashboard_admin")).status_code, 403
        )


class ErrorPageTests(TestCase):
    def test_custom_404_page(self):
        response = self.client.get("/does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Page not found", status_code=404)

    def test_custom_403_page(self):
        vendor = CustomUser.objects.create_user(
            "v", password="pw", role=CustomUser.Role.VENDOR
        )
        self.client.force_login(vendor)
        response = self.client.get(reverse("stalls:list"))
        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, "403.html")

    def test_invalid_agreement_id_returns_404(self):
        staff = CustomUser.objects.create_user(
            "s", password="pw", role=CustomUser.Role.STAFF
        )
        self.client.force_login(staff)
        self.assertEqual(
            self.client.get(
                reverse("agreements:detail", args=[9999])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("agreements:update", args=[9999])
            ).status_code,
            404,
        )
