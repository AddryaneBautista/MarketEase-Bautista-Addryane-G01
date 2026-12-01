from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from agreements.models import Agreement
from locations.models import Location
from sections.models import Section
from stall_types.models import StallType
from stalls.models import Stall
from vendors.models import Vendor

from .models import Payment

Role = CustomUser.Role


class PaymentTests(TestCase):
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

        self.stall, self.stall2 = stall("A-1"), stall("A-2")
        self.staff = CustomUser.objects.create_user(
            "staff", password="pw", role=Role.STAFF
        )
        self.staff2 = CustomUser.objects.create_user(
            "staff2", password="pw", role=Role.STAFF
        )
        self.vendor_user = CustomUser.objects.create_user(
            "vendor1", password="pw", role=Role.VENDOR
        )
        self.vendor = Vendor.objects.create(
            user=self.vendor_user,
            first_name="Own",
            last_name="Vendor",
            contact_number="09170000001",
            address="x",
        )
        other = Vendor.objects.create(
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
            vendor=other,
            stall=self.stall2,
            start_date=self.today,
            end_date=end,
            monthly_rate="1000.00",
        )
        self.month = self.today.replace(day=1)

    def make_payment(
        self, agreement=None, month=None, paid="0", due_in=7, **kw
    ):
        return Payment.objects.create(
            agreement=agreement or self.agreement,
            billing_month=month or self.month,
            due_date=self.today + timedelta(days=due_in),
            amount_due=Decimal("1000.00"),
            amount_paid=Decimal(paid),
            **kw,
        )

    def payload(self, **kw):
        data = {
            "agreement": self.agreement.pk,
            "billing_month": self.month,
            "due_date": self.today + timedelta(days=7),
            "payment_date": "",
            "amount_due": "1000.00",
            "amount_paid": "0",
        }
        data.update(kw)
        return data

    # --- status computation ---
    def test_status_pending_partial_paid_overdue(self):
        def status(paid, due_in):
            return Payment(
                amount_due=Decimal("1000"),
                amount_paid=Decimal(paid),
                due_date=self.today + timedelta(days=due_in),
            ).compute_status()

        self.assertEqual(status("0", 5), Payment.PENDING)
        self.assertEqual(status("400", 5), Payment.PARTIAL)
        self.assertEqual(status("1000", 5), Payment.PAID)
        self.assertEqual(status("400", -1), Payment.OVERDUE)
        self.assertEqual(status("1000", -1), Payment.PAID)

    def test_payment_status_is_saved_when_amount_is_paid(self):
        payment = self.make_payment(paid="1000")
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.PAID)

    def test_refresh_overdue_marks_unpaid_and_partial_only(self):
        m2 = (self.month - timedelta(days=1)).replace(day=1)
        m3 = (m2 - timedelta(days=1)).replace(day=1)
        pending = self.make_payment(month=self.month)
        partial = self.make_payment(month=m2, paid="400")
        paid = self.make_payment(month=m3, paid="1000")
        Payment.objects.update(due_date=self.today - timedelta(days=1))
        Payment.refresh_overdue()
        for p in (pending, partial, paid):
            p.refresh_from_db()
        self.assertEqual(pending.status, Payment.OVERDUE)
        self.assertEqual(partial.status, Payment.OVERDUE)
        self.assertEqual(paid.status, Payment.PAID)

    # --- create ---
    def test_create_valid_payment(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse("payments:create"), self.payload())
        self.assertRedirects(response, reverse("payments:list"))
        payment = Payment.objects.get()
        self.assertEqual(payment.status, Payment.PENDING)
        self.assertEqual(payment.received_by, self.staff)

    def test_blank_amount_due_uses_agreement_rate(self):
        self.client.force_login(self.staff)
        self.client.post(
            reverse("payments:create"), self.payload(amount_due="")
        )
        self.assertEqual(Payment.objects.get().amount_due, Decimal("1000.00"))

    def test_create_rejects_overpayment(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("payments:create"), self.payload(amount_paid="1500")
        )
        self.assertIn("amount_paid", response.context["form"].errors)
        self.assertEqual(Payment.objects.count(), 0)

    def test_create_rejects_due_date_before_billing_month(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("payments:create"),
            self.payload(due_date=self.month - timedelta(days=1)),
        )
        self.assertIn("due_date", response.context["form"].errors)

    def test_create_rejects_duplicate_billing_month(self):
        self.make_payment()
        self.client.force_login(self.staff)
        response = self.client.post(reverse("payments:create"), self.payload())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Payment.objects.count(), 1)

    def test_create_rejects_inactive_agreement(self):
        Agreement.objects.filter(pk=self.agreement.pk).update(
            status=Agreement.TERMINATED
        )
        self.client.force_login(self.staff)
        response = self.client.post(reverse("payments:create"), self.payload())
        self.assertIn("agreement", response.context["form"].errors)
        self.assertEqual(Payment.objects.count(), 0)

    # --- update ---
    def test_update_keeps_original_received_by(self):
        payment = self.make_payment(received_by=self.staff)
        self.client.force_login(self.staff2)
        self.client.post(
            reverse("payments:update", args=[payment.pk]),
            self.payload(amount_paid="500", payment_date=self.today),
        )
        payment.refresh_from_db()
        self.assertEqual(payment.received_by, self.staff)
        self.assertEqual(payment.status, Payment.PARTIAL)

    # --- access ---
    def test_vendor_sees_only_own_payments(self):
        own = self.make_payment()
        self.make_payment(agreement=self.other_agreement)
        self.client.force_login(self.vendor_user)
        response = self.client.get(reverse("payments:list"))
        self.assertEqual(list(response.context["payments"]), [own])
        self.assertContains(response, 'name="status"')
        self.assertNotContains(response, 'name="q"')
        self.assertNotContains(response, 'name="section"')
        self.assertNotContains(response, 'name="type"')

    def test_staff_sees_payment_manager_filters(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("payments:list"))
        self.assertContains(response, 'name="q"')
        self.assertContains(response, 'name="status"')
        self.assertContains(response, 'name="section"')
        self.assertContains(response, 'name="type"')

    def test_vendor_cannot_create_update_or_delete(self):
        payment = self.make_payment()
        self.client.force_login(self.vendor_user)
        self.assertEqual(
            self.client.post(
                reverse("payments:create"), self.payload()
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("payments:update", args=[payment.pk]), self.payload()
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("payments:delete", args=[payment.pk])
            ).status_code,
            403,
        )
        self.assertTrue(Payment.objects.filter(pk=payment.pk).exists())
