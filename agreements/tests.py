from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from accounts.models import CustomUser
from locations.models import Location
from sections.models import Section
from stall_types.models import StallType
from stalls.models import Stall
from vendors.models import Vendor
from .models import Agreement


class AgreementModelTests(TestCase):
    def setUp(self):
        location = Location.objects.create(name="Main Market")
        section = Section.objects.create(location=location, name="A")
        stall_type = StallType.objects.create(name="Regular")
        self.stall = Stall.objects.create(
            section=section,
            stall_type=stall_type,
            stall_number="A-1",
            area_sqm="10.00",
            monthly_rate="1000.00",
        )
        self.vendor = Vendor.objects.create(
            first_name="Test",
            last_name="Vendor",
            contact_number="09170000000",
            address="Test address",
        )

    def test_status_is_constrained_in_database(self):
        today = timezone.localdate()
        agreement = Agreement.objects.create(
            vendor=self.vendor,
            stall=self.stall,
            start_date=today,
            end_date=today + timedelta(days=30),
            monthly_rate="1000.00",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Agreement.objects.filter(pk=agreement.pk).update(status="INVALID")

    def test_dashboard_expires_ended_agreement_and_frees_stall(self):
        today = timezone.localdate()
        agreement = Agreement.objects.create(
            vendor=self.vendor,
            stall=self.stall,
            start_date=today - timedelta(days=30),
            end_date=today - timedelta(days=1),
            monthly_rate="1000.00",
        )
        Stall.objects.filter(pk=self.stall.pk).update(status=Stall.OCCUPIED)
        staff = CustomUser.objects.create_user(
            username="staff",
            password="password",
            role=CustomUser.Role.STAFF,
        )
        self.client.force_login(staff)

        response = self.client.get("/dashboard/staff/")

        self.assertEqual(response.status_code, 200)
        agreement.refresh_from_db()
        self.stall.refresh_from_db()
        self.assertEqual(agreement.status, Agreement.EXPIRED)
        self.assertEqual(self.stall.status, Stall.AVAILABLE)
