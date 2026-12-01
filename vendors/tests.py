from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from agreements.models import Agreement
from locations.models import Location
from sections.models import Section
from stall_types.models import StallType
from stalls.models import Stall

from .forms import VendorForm
from .models import Vendor


class VendorTests(TestCase):
    def setUp(self):
        self.staff = CustomUser.objects.create_user(
            "staff", password="pw", role=CustomUser.Role.STAFF
        )
        self.vendor = Vendor.objects.create(
            first_name="Test",
            last_name="Vendor",
            contact_number="09170000000",
            address="x",
        )
        self.client.force_login(self.staff)

    def payload(self, **kw):
        data = {
            "first_name": "New",
            "last_name": "Vendor",
            "business_name": "",
            "contact_number": "09170000099",
            "address": "Somewhere",
            "is_active": "on",
        }
        data.update(kw)
        return data

    def make_agreement(self):
        location = Location.objects.create(name="Main Market")
        section = Section.objects.create(location=location, name="A")
        stall_type = StallType.objects.create(name="Regular")
        stall = Stall.objects.create(
            section=section,
            stall_type=stall_type,
            stall_number="A-1",
            area_sqm="10.00",
            monthly_rate="1000.00",
        )
        today = timezone.localdate()
        return Agreement.objects.create(
            vendor=self.vendor,
            stall=stall,
            start_date=today,
            end_date=today + timedelta(days=30),
            monthly_rate="1000.00",
        )

    def test_form_has_no_account_link_field(self):
        self.assertNotIn("user", VendorForm().fields)

    def test_create_valid_vendor(self):
        response = self.client.post(reverse("vendors:create"), self.payload())
        self.assertRedirects(response, reverse("vendors:list"))
        self.assertTrue(
            Vendor.objects.filter(contact_number="09170000099").exists()
        )

    def test_create_rejects_duplicate_contact_number(self):
        response = self.client.post(
            reverse("vendors:create"),
            self.payload(contact_number="09170000000"),
        )
        self.assertIn("contact_number", response.context["form"].errors)
        self.assertEqual(Vendor.objects.count(), 1)

    def test_create_rejects_missing_required_fields(self):
        response = self.client.post(
            reverse("vendors:create"), self.payload(first_name="", address="")
        )
        errors = response.context["form"].errors
        self.assertIn("first_name", errors)
        self.assertIn("address", errors)

    def test_delete_blocked_when_agreements_exist(self):
        self.make_agreement()
        response = self.client.post(
            reverse("vendors:delete", args=[self.vendor.pk]), follow=True
        )
        self.assertTrue(Vendor.objects.filter(pk=self.vendor.pk).exists())
        self.assertContains(response, "Cannot delete")

    def test_delete_unused_vendor(self):
        self.client.post(reverse("vendors:delete", args=[self.vendor.pk]))
        self.assertFalse(Vendor.objects.filter(pk=self.vendor.pk).exists())
