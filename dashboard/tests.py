from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from agreements.models import Agreement
from locations.models import Location
from payments.models import Payment
from sections.models import Section
from stall_types.models import StallType
from stalls.models import Stall
from vendors.models import Vendor


class DashboardTests(TestCase):
    def create_agreement(self, vendor, stall_number):
        location, _ = Location.objects.get_or_create(name="Main Market")
        section, _ = Section.objects.get_or_create(location=location, name="A")
        stall_type, _ = StallType.objects.get_or_create(name="Regular")
        stall = Stall.objects.create(
            section=section,
            stall_type=stall_type,
            stall_number=stall_number,
            area_sqm=Decimal("10.00"),
            monthly_rate=Decimal("1000.00"),
        )
        today = timezone.localdate()
        return Agreement.objects.create(
            vendor=vendor,
            stall=stall,
            start_date=today,
            end_date=today + timedelta(days=365),
            monthly_rate=Decimal("1000.00"),
        )

    def test_admin_dashboard_shows_marketplace_summary(self):
        admin = CustomUser.objects.create_user(
            username="admin",
            email="admin@example.com",
            password="password",
            role=CustomUser.Role.ADMIN,
        )
        Vendor.objects.create(
            first_name="Market",
            last_name="Vendor",
            contact_number="09170000000",
            address="Test address",
        )
        self.client.force_login(admin)

        response = self.client.get("/dashboard/admin/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["dashboard_stats"]["vendors"], 1)
        self.assertContains(response, reverse("user_list"))
        self.assertContains(response, "Available stalls")
        self.assertNotContains(response, 'aria-label="Back to dashboard"')

    def test_signed_out_login_has_no_back_button_or_public_signup_link(self):
        response = self.client.get("/accounts/login/")

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "market-navbar")
        self.assertNotContains(response, 'aria-label="Back to dashboard"')
        self.assertNotContains(response, "Sign up")
        self.assertNotContains(
            response, "New accounts are created by an administrator."
        )

    def test_other_authenticated_screens_have_dashboard_back_button(self):
        user = CustomUser.objects.create_user(
            username="staff",
            email="staff@example.com",
            password="password",
            role=CustomUser.Role.STAFF,
        )
        self.client.force_login(user)

        response = self.client.get("/accounts/profile/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'aria-label="Back to dashboard"')
        self.assertNotContains(response, 'aria-label="Manage users"')

    def test_vendor_dashboard_only_counts_their_agreements(self):
        user = CustomUser.objects.create_user(
            username="vendor",
            email="vendor@example.com",
            password="password",
            role=CustomUser.Role.VENDOR,
        )
        own_vendor = Vendor.objects.create(
            user=user,
            first_name="Current",
            last_name="Vendor",
            contact_number="09170000001",
            address="Test address",
        )
        another_vendor = Vendor.objects.create(
            first_name="Other",
            last_name="Vendor",
            contact_number="09170000002",
            address="Test address",
        )
        self.create_agreement(own_vendor, "A-1")
        self.create_agreement(another_vendor, "A-2")
        self.client.force_login(user)

        response = self.client.get("/dashboard/vendor/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["dashboard_stats"]["agreements"], 1)
        self.assertEqual(
            response.context["dashboard_stats"]["active_agreements"], 1
        )
        self.assertNotContains(response, 'aria-label="Back to dashboard"')

    def test_dashboard_refreshes_overdue_payment_status(self):
        admin = CustomUser.objects.create_user(
            username="admin",
            email="admin@example.com",
            password="password",
            role=CustomUser.Role.ADMIN,
        )
        vendor = Vendor.objects.create(
            first_name="Market",
            last_name="Vendor",
            contact_number="09170000000",
            address="Test address",
        )
        agreement = self.create_agreement(vendor, "A-1")
        today = timezone.localdate()
        payment = Payment.objects.create(
            agreement=agreement,
            billing_month=today.replace(day=1),
            due_date=today + timedelta(days=1),
            amount_due=Decimal("1000.00"),
            amount_paid=Decimal("0.00"),
        )
        Payment.objects.filter(pk=payment.pk).update(
            due_date=today - timedelta(days=1),
            status=Payment.PARTIAL,
        )
        self.client.force_login(admin)

        response = self.client.get("/dashboard/admin/")

        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.OVERDUE)
        self.assertEqual(
            response.context["dashboard_stats"]["overdue_payments"], 1
        )
