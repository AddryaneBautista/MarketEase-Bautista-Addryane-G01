from django.contrib import admin

from .forms import AgreementForm
from .models import Agreement


@admin.register(Agreement)
class AgreementAdmin(admin.ModelAdmin):
    form = AgreementForm
    list_display = (
        "id",
        "vendor",
        "stall",
        "start_date",
        "end_date",
        "status",
    )
