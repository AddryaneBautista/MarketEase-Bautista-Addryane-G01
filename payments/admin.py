from django.contrib import admin

from .forms import PaymentForm
from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    form = PaymentForm
