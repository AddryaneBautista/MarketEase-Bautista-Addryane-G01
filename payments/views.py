from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import ProtectedError, Q
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from accounts.models import CustomUser
from sections.models import Section
from stall_types.models import StallType
from .forms import PaymentForm
from .models import Payment

Role = CustomUser.Role
MANAGER_ROLES = (Role.ADMIN, Role.STAFF)


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.role in MANAGER_ROLES


class PaymentListView(LoginRequiredMixin, ListView):
    template_name = "payments/payment_list.html"
    context_object_name = "payments"
    paginate_by = 10

    def get_queryset(self):
        Payment.refresh_overdue()
        qs = Payment.objects.select_related("agreement__vendor", "agreement__stall")
        if self.request.user.role not in MANAGER_ROLES:
            qs = qs.filter(agreement__vendor__user=self.request.user)
        q = self.request.GET.get("q", "").strip()
        status = self.request.GET.get("status", "")
        if q:
            qs = qs.filter(Q(agreement__vendor__first_name__icontains=q)
                           | Q(agreement__vendor__last_name__icontains=q)
                           | Q(agreement__vendor__business_name__icontains=q)
                           | Q(agreement__stall__stall_number__icontains=q))
        if status:
            qs = qs.filter(status=status)
        g = self.request.GET
        if g.get("section", "").isdigit():
            qs = qs.filter(agreement__stall__section_id=g["section"])
        if g.get("type", "").isdigit():
            qs = qs.filter(agreement__stall__stall_type_id=g["type"])
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["statuses"] = Payment.STATUS_CHOICES
        ctx["can_manage"] = self.request.user.role in MANAGER_ROLES
        ctx["sections"] = Section.objects.select_related("location").order_by("location__name", "name")
        ctx["types"] = StallType.objects.order_by("name")
        return ctx


class PaymentCreateView(StaffRequiredMixin, SuccessMessageMixin, CreateView):
    model = Payment
    form_class = PaymentForm
    template_name = "payments/payment_form.html"
    success_url = reverse_lazy("payments:list")
    success_message = "Payment recorded."

    def form_valid(self, form):
        form.instance.received_by = self.request.user
        return super().form_valid(form)


class PaymentUpdateView(StaffRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Payment
    form_class = PaymentForm
    template_name = "payments/payment_form.html"
    success_url = reverse_lazy("payments:list")
    success_message = "Payment updated."

    def form_valid(self, form):
        if not form.instance.received_by_id:
            form.instance.received_by = self.request.user
        return super().form_valid(form)


class PaymentDeleteView(StaffRequiredMixin, DeleteView):
    model = Payment
    template_name = "payments/payment_confirm_delete.html"
    success_url = reverse_lazy("payments:list")

    def form_valid(self, form):
        try:
            self.object.delete()
        except ProtectedError:
            messages.error(self.request, "Cannot delete: this payment has related records.")
        else:
            messages.success(self.request, "Payment deleted.")
        return redirect(self.success_url)
