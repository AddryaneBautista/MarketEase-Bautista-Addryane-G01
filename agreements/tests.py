from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from locations.models import Location
from payments.models import Payment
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
                Agreement.objects.filter(pk=agreement.pk).update(
                    status="INVALID"
                )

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


class AgreementViewTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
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

        self.stall, self.stall2, self.stall3 = (
            stall("A-1"),
            stall("A-2"),
            stall("A-3"),
        )
        Role = CustomUser.Role
        self.staff = CustomUser.objects.create_user(
            "staff", password="pw", role=Role.STAFF
        )
        self.vendor_user = CustomUser.objects.create_user(
            "vendor1", password="pw", role=Role.VENDOR
        )
        other_user = CustomUser.objects.create_user(
            "vendor2", password="pw", role=Role.VENDOR
        )
        self.vendor = Vendor.objects.create(
            user=self.vendor_user,
            first_name="Own",
            last_name="Vendor",
            contact_number="09170000001",
            address="x",
        )
        self.other_vendor = Vendor.objects.create(
            user=other_user,
            first_name="Other",
            last_name="Vendor",
            contact_number="09170000002",
            address="x",
        )
        end = self.today + timedelta(days=365)
        self.agreement = Agreement.objects.create(
            vendor=self.vendor,
            stall=self.stall,
            start_date=self.today,
            end_date=end,
            monthly_rate="1000.00",
        )
        self.other_agreement = Agreement.objects.create(
            vendor=self.other_vendor,
            stall=self.stall2,
            start_date=self.today,
            end_date=end,
            monthly_rate="1000.00",
        )
        Stall.objects.filter(pk__in=[self.stall.pk, self.stall2.pk]).update(
            status=Stall.OCCUPIED
        )

    def payload(self, **kw):
        data = {
            "vendor": self.vendor.pk,
            "stall": self.stall3.pk,
            "start_date": self.today,
            "end_date": self.today + timedelta(days=30),
            "monthly_rate": "1000.00",
            "status": Agreement.ACTIVE,
        }
        data.update(kw)
        return data

    # --- valid input ---
    def test_create_valid_agreement_occupies_stall(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("agreements:create"), self.payload()
        )
        self.assertRedirects(response, reverse("agreements:list"))
        self.assertEqual(Agreement.objects.count(), 3)
        self.stall3.refresh_from_db()
        self.assertEqual(self.stall3.status, Stall.OCCUPIED)
        self.assertEqual(
            Agreement.objects.latest("created_at").created_by, self.staff
        )

    # --- invalid input ---
    def test_create_rejects_end_before_start(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("agreements:create"),
            self.payload(
                start_date=self.today + timedelta(days=10),
                end_date=self.today + timedelta(days=5),
            ),
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("end_date", response.context["form"].errors)
        self.assertEqual(Agreement.objects.count(), 2)

    def test_create_rejects_zero_rate(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("agreements:create"), self.payload(monthly_rate="0")
        )
        self.assertIn("monthly_rate", response.context["form"].errors)
        self.assertEqual(Agreement.objects.count(), 2)

    def test_create_rejects_occupied_stall(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("agreements:create"), self.payload(stall=self.stall.pk)
        )
        self.assertIn("stall", response.context["form"].errors)
        self.assertEqual(Agreement.objects.count(), 2)

    def test_create_rejects_active_with_past_end_date(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("agreements:create"),
            self.payload(
                start_date=self.today - timedelta(days=30),
                end_date=self.today - timedelta(days=1),
            ),
        )
        self.assertIn("end_date", response.context["form"].errors)

    # --- login required ---
    def test_list_requires_login(self):
        url = reverse("agreements:list")
        response = self.client.get(url)
        self.assertRedirects(response, f"{reverse('login')}?next={url}")

    # --- blocked access / role checks ---
    def test_vendor_cannot_create(self):
        self.client.force_login(self.vendor_user)
        self.assertEqual(
            self.client.get(reverse("agreements:create")).status_code, 403
        )
        self.assertEqual(
            self.client.post(
                reverse("agreements:create"), self.payload()
            ).status_code,
            403,
        )
        self.assertEqual(Agreement.objects.count(), 2)

    def test_vendor_cannot_update_or_delete_own_agreement(self):
        self.client.force_login(self.vendor_user)
        update = reverse("agreements:update", args=[self.agreement.pk])
        delete = reverse("agreements:delete", args=[self.agreement.pk])
        self.assertEqual(
            self.client.post(
                update,
                self.payload(stall=self.stall.pk, status=Agreement.TERMINATED),
            ).status_code,
            403,
        )
        self.assertEqual(self.client.post(delete).status_code, 403)
        self.agreement.refresh_from_db()
        self.assertEqual(self.agreement.status, Agreement.ACTIVE)

    def test_vendor_list_shows_only_own_agreements(self):
        self.client.force_login(self.vendor_user)
        response = self.client.get(reverse("agreements:list"))
        agreements = list(response.context["agreements"])
        self.assertEqual(len(agreements), 1)
        self.assertEqual(agreements[0].vendor, self.vendor)

    def test_vendor_cannot_view_another_vendors_agreement(self):
        self.client.force_login(self.vendor_user)
        response = self.client.get(
            reverse("agreements:detail", args=[self.other_agreement.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_vendor_can_view_own_agreement(self):
        self.client.force_login(self.vendor_user)
        response = self.client.get(
            reverse("agreements:detail", args=[self.agreement.pk])
        )
        self.assertEqual(response.status_code, 200)

    # --- update / delete rules ---
    def test_terminating_agreement_frees_stall(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("agreements:update", args=[self.agreement.pk]),
            self.payload(stall=self.stall.pk, status=Agreement.TERMINATED),
        )
        self.assertRedirects(response, reverse("agreements:list"))
        self.stall.refresh_from_db()
        self.assertEqual(self.stall.status, Stall.AVAILABLE)

    def test_editing_old_agreement_keeps_stall_with_other_active_agreement(
        self,
    ):
        old = Agreement.objects.create(
            vendor=self.vendor,
            stall=self.stall2,
            status=Agreement.EXPIRED,
            start_date=self.today - timedelta(days=60),
            end_date=self.today - timedelta(days=30),
            monthly_rate="1000.00",
        )
        self.client.force_login(self.staff)
        self.client.post(
            reverse("agreements:update", args=[old.pk]),
            self.payload(
                stall=self.stall2.pk,
                status=Agreement.EXPIRED,
                start_date=self.today - timedelta(days=60),
                end_date=self.today - timedelta(days=30),
            ),
        )
        self.stall2.refresh_from_db()
        self.assertEqual(self.stall2.status, Stall.OCCUPIED)

    def test_delete_get_shows_confirmation_and_does_not_delete(self):
        self.client.force_login(self.staff)
        response = self.client.get(
            reverse("agreements:delete", args=[self.agreement.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response, "agreements/agreement_confirm_delete.html"
        )
        self.assertTrue(
            Agreement.objects.filter(pk=self.agreement.pk).exists()
        )

    def test_delete_active_agreement_frees_stall(self):
        self.client.force_login(self.staff)
        self.client.post(
            reverse("agreements:delete", args=[self.agreement.pk])
        )
        self.assertFalse(
            Agreement.objects.filter(pk=self.agreement.pk).exists()
        )
        self.stall.refresh_from_db()
        self.assertEqual(self.stall.status, Stall.AVAILABLE)

    def test_delete_blocked_when_payments_exist(self):
        Payment.objects.create(
            agreement=self.agreement,
            billing_month=self.today.replace(day=1),
            due_date=self.today + timedelta(days=7),
            amount_due=Decimal("1000.00"),
        )
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("agreements:delete", args=[self.agreement.pk]), follow=True
        )
        self.assertTrue(
            Agreement.objects.filter(pk=self.agreement.pk).exists()
        )
        self.assertContains(response, "Cannot delete")

    def test_status_filter(self):
        self.client.force_login(self.staff)
        response = self.client.get(
            reverse("agreements:list"), {"status": Agreement.EXPIRED}
        )
        self.assertEqual(len(response.context["agreements"]), 0)

    def test_vendor_only_sees_status_filter(self):
        self.client.force_login(self.vendor_user)
        response = self.client.get(reverse("agreements:list"))
        self.assertContains(response, 'name="status"')
        self.assertNotContains(response, 'name="q"')
        self.assertNotContains(response, 'name="section"')
        self.assertNotContains(response, 'name="type"')

    def test_agreement_detail_actions_are_role_aware(self):
        detail_url = reverse("agreements:detail", args=[self.agreement.pk])
        self.client.force_login(self.vendor_user)
        response = self.client.get(detail_url)
        self.assertContains(response, "Back to list")
        self.assertNotContains(
            response, reverse("agreements:update", args=[self.agreement.pk])
        )

        self.client.force_login(self.staff)
        response = self.client.get(detail_url)
        self.assertContains(response, "Back to list")
        self.assertContains(
            response, reverse("agreements:update", args=[self.agreement.pk])
        )
