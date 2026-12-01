from django import forms
from django.db.models import Q
from django.utils import timezone

from agreements.models import Agreement

from .models import Payment


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = [
            "agreement",
            "billing_month",
            "due_date",
            "payment_date",
            "amount_due",
            "amount_paid",
        ]
        widgets = {
            "billing_month": forms.DateInput(attrs={"type": "date"}),
            "due_date": forms.DateInput(attrs={"type": "date"}),
            "payment_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        Agreement.expire_past_due()
        q = Q(status=Agreement.ACTIVE)
        if self.instance.pk:
            q |= Q(pk=self.instance.agreement_id)
        self.fields["agreement"].queryset = Agreement.objects.filter(
            q
        ).select_related("vendor", "stall")
        self.fields["billing_month"].help_text = (
            "Normalized to the first day of the month."
        )
        self.fields["amount_paid"].initial = 0
        self.fields["amount_due"].required = False
        self.fields["amount_due"].help_text = (
            "Leave blank to use the agreement's monthly rate."
        )

    def clean_billing_month(self):
        return self.cleaned_data["billing_month"].replace(day=1)

    def clean(self):
        cleaned = super().clean()
        agreement = cleaned.get("agreement")
        if cleaned.get("amount_due") is None and agreement:
            cleaned["amount_due"] = agreement.monthly_rate
        due, paid = cleaned.get("amount_due"), cleaned.get("amount_paid")
        billing, due_date = cleaned.get("billing_month"), cleaned.get(
            "due_date"
        )
        if billing and due_date and due_date < billing:
            self.add_error(
                "due_date",
                "Due date cannot be earlier than the billing month.",
            )
        if due is not None and due <= 0:
            self.add_error(
                "amount_due", "Amount due must be greater than zero."
            )
        if paid is not None and paid < 0:
            self.add_error("amount_paid", "Amount paid cannot be negative.")
        if due and paid is not None and paid > due:
            self.add_error(
                "amount_paid", "Amount paid cannot exceed the amount due."
            )
        if paid and paid > 0 and not cleaned.get("payment_date"):
            cleaned["payment_date"] = timezone.localdate()
        return cleaned
