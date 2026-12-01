from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse
from django.views.generic import RedirectView, TemplateView

from accounts.models import CustomUser
from agreements.models import Agreement
from payments.models import Payment
from stalls.models import Stall
from vendors.models import Vendor

Role = CustomUser.Role


class RoleDashboardView(LoginRequiredMixin, UserPassesTestMixin, TemplateView):
    role = None

    def test_func(self):
        return self.request.user.role == self.role  # wrong role -> 403

    def get_template_names(self):
        return [f"dashboard/{self.role.lower()}.html"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        Agreement.expire_past_due()
        Payment.refresh_overdue()
        if self.role in (Role.ADMIN, Role.STAFF):
            context["dashboard_stats"] = {
                "vendors": Vendor.objects.count(),
                "available_stalls": Stall.objects.filter(
                    status=Stall.AVAILABLE
                ).count(),
                "active_agreements": Agreement.objects.filter(
                    status=Agreement.ACTIVE
                ).count(),
                "overdue_payments": Payment.objects.filter(
                    status=Payment.OVERDUE
                ).count(),
            }
        else:
            agreements = Agreement.objects.filter(
                vendor__user=self.request.user
            )
            payments = Payment.objects.filter(
                agreement__vendor__user=self.request.user
            )
            context["dashboard_stats"] = {
                "agreements": agreements.count(),
                "active_agreements": agreements.filter(
                    status=Agreement.ACTIVE
                ).count(),
                "overdue_payments": payments.filter(
                    status=Payment.OVERDUE
                ).count(),
            }
        return context


class AdminDashboardView(RoleDashboardView):
    role = Role.ADMIN


class StaffDashboardView(RoleDashboardView):
    role = Role.STAFF


class VendorDashboardView(RoleDashboardView):
    role = Role.VENDOR


class DashboardRedirectView(LoginRequiredMixin, RedirectView):
    def get_redirect_url(self, *args, **kwargs):
        return reverse(f"dashboard_{self.request.user.role.lower()}")
