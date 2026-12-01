from django import forms

from .models import Vendor


class VendorForm(forms.ModelForm):
    class Meta:
        model = Vendor
        fields = [
            "first_name",
            "last_name",
            "business_name",
            "contact_number",
            "address",
            "is_active",
        ]
