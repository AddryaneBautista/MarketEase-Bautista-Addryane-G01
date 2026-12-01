from django.core.management.base import BaseCommand

from agreements.models import Agreement
from payments.models import Payment


class Command(BaseCommand):
    help = "Expire past-due agreements and mark overdue payments."

    def handle(self, *args, **opts):
        a = Agreement.expire_past_due()
        p = Payment.refresh_overdue()
        self.stdout.write(
            f"Expired {a} agreement(s); marked {p} payment(s) overdue."
        )
