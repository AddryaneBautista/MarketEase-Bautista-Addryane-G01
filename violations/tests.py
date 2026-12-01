from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from agreements.models import Agreement
from inspections.models import Inspection
from locations.models import Location
from sections.models import Section
from stall_types.models import StallType
from stalls.models import Stall
from vendors.models import Vendor

from .models import Violation


class ViolationTests(TestCase):
    def setUp(self):
        today = self.today = timezone.localdate()
        location = Location.objects.create(name="Main Market")
        section = Section.objects.create(location=location, name="A")
        stall_type = StallType.objects.create(name="Regular")

        def stall(number):
            return Stall.objects.create(
                section=section,
                stall_type=stall_type,
                stall_number=number,
                area_sqm="10.00",
                monthly_rate="1000.00",
            )

        self.stall, self.stall2 = stall("A-1"), stall("A-2")
        self.vendor = Vendor.objects.create(
            first_name="Has",
            last_name="Agreement",
            contact_number="09170000001",
            address="x",
        )
        self.no_agreement_vendor = Vendor.objects.create(
            first_name="No",
            last_name="Agreement",
            contact_number="09170000002",
            address="x",
        )
        Agreement.objects.create(
            vendor=self.vendor,
            stall=self.stall,
            start_date=today,
            end_date=today.replace(year=today.year + 1),
            monthly_rate="1000.00",
        )
        self.staff = CustomUser.objects.create_user(
            "staff", password="pw", role=CustomUser.Role.STAFF
        )
        self.client.force_login(self.staff)

    def payload(self, **kw):
        data = {
            "vendor": self.vendor.pk,
            "stall": self.stall.pk,
            "inspection": "",
            "description": "Blocked walkway",
            "violation_date": self.today,
            "fine_amount": "100.00",
            "status": Violation.OPEN,
        }
        data.update(kw)
        return data

    def test_fine_is_constrained_in_database(self):
        violation = Violation.objects.create(
            vendor=self.vendor, stall=self.stall, description="x"
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Violation.objects.filter(pk=violation.pk).update(
                    fine_amount=-1
                )

    def test_create_valid_violation(self):
        response = self.client.post(
            reverse("violations:create"), self.payload()
        )
        self.assertRedirects(response, reverse("violations:list"))
        self.assertEqual(Violation.objects.count(), 1)

    def test_create_rejects_vendor_without_agreement_on_stall(self):
        response = self.client.post(
            reverse("violations:create"),
            self.payload(vendor=self.no_agreement_vendor.pk),
        )
        self.assertIn("stall", response.context["form"].errors)
        self.assertEqual(Violation.objects.count(), 0)

    def test_create_rejects_negative_fine(self):
        response = self.client.post(
            reverse("violations:create"), self.payload(fine_amount="-5")
        )
        self.assertIn("fine_amount", response.context["form"].errors)

    def test_create_rejects_inspection_from_another_stall(self):
        inspection = Inspection.objects.create(
            stall=self.stall2, inspector=self.staff, result=Inspection.FAILED
        )
        response = self.client.post(
            reverse("violations:create"),
            self.payload(inspection=inspection.pk),
        )
        self.assertIn("inspection", response.context["form"].errors)
        self.assertEqual(Violation.objects.count(), 0)
