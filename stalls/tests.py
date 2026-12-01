from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from agreements.models import Agreement
from locations.models import Location
from sections.models import Section
from stall_types.models import StallType
from vendors.models import Vendor

from .models import Stall


class StallTests(TestCase):
    def setUp(self):
        location = Location.objects.create(name="Main Market")
        self.section = Section.objects.create(location=location, name="A")
        self.stall_type = StallType.objects.create(name="Regular")
        self.stall = Stall.objects.create(
            section=self.section,
            stall_type=self.stall_type,
            stall_number="A-1",
            area_sqm="10.00",
            monthly_rate="1000.00",
        )
        self.staff = CustomUser.objects.create_user(
            "staff", password="pw", role=CustomUser.Role.STAFF
        )
        self.client.force_login(self.staff)

    def payload(self, **kw):
        data = {
            "section": self.section.pk,
            "stall_type": self.stall_type.pk,
            "stall_number": "A-2",
            "area_sqm": "10.00",
            "monthly_rate": "1000.00",
            "status": Stall.AVAILABLE,
        }
        data.update(kw)
        return data

    def make_active_agreement(self):
        vendor = Vendor.objects.create(
            first_name="Test",
            last_name="Vendor",
            contact_number="09170000000",
            address="x",
        )
        today = timezone.localdate()
        agreement = Agreement.objects.create(
            vendor=vendor,
            stall=self.stall,
            start_date=today,
            end_date=today + timedelta(days=365),
            monthly_rate="1000.00",
        )
        Stall.objects.filter(pk=self.stall.pk).update(status=Stall.OCCUPIED)
        return agreement

    def test_status_is_constrained_in_database(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Stall.objects.filter(pk=self.stall.pk).update(status="INVALID")

    def test_create_valid_stall(self):
        response = self.client.post(reverse("stalls:create"), self.payload())
        self.assertRedirects(response, reverse("stalls:list"))
        self.assertTrue(Stall.objects.filter(stall_number="A-2").exists())

    def test_create_rejects_zero_area_and_rate(self):
        response = self.client.post(
            reverse("stalls:create"),
            self.payload(area_sqm="0", monthly_rate="0"),
        )
        errors = response.context["form"].errors
        self.assertIn("area_sqm", errors)
        self.assertIn("monthly_rate", errors)
        self.assertEqual(Stall.objects.count(), 1)

    def test_create_rejects_duplicate_stall_number(self):
        response = self.client.post(
            reverse("stalls:create"), self.payload(stall_number="A-1")
        )
        self.assertIn("stall_number", response.context["form"].errors)
        self.assertEqual(Stall.objects.count(), 1)

    def test_create_rejects_occupied_status_without_agreement(self):
        response = self.client.post(
            reverse("stalls:create"), self.payload(status=Stall.OCCUPIED)
        )
        self.assertIn("status", response.context["form"].errors)
        self.assertEqual(Stall.objects.count(), 1)

    def test_status_change_blocked_while_agreement_is_active(self):
        self.make_active_agreement()
        response = self.client.post(
            reverse("stalls:update", args=[self.stall.pk]),
            self.payload(stall_number="A-1", status=Stall.AVAILABLE),
        )
        self.assertIn("status", response.context["form"].errors)
        self.stall.refresh_from_db()
        self.assertEqual(self.stall.status, Stall.OCCUPIED)

    def test_delete_blocked_when_agreements_exist(self):
        self.make_active_agreement()
        response = self.client.post(
            reverse("stalls:delete", args=[self.stall.pk]), follow=True
        )
        self.assertTrue(Stall.objects.filter(pk=self.stall.pk).exists())
        self.assertContains(response, "Cannot delete")

    def test_delete_unused_stall(self):
        self.client.post(reverse("stalls:delete", args=[self.stall.pk]))
        self.assertFalse(Stall.objects.filter(pk=self.stall.pk).exists())
