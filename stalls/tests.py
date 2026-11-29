from django.db import IntegrityError, transaction
from django.test import TestCase

from locations.models import Location
from sections.models import Section
from stall_types.models import StallType
from .models import Stall


class StallModelTests(TestCase):
    def test_status_is_constrained_in_database(self):
        location = Location.objects.create(name="Main Market")
        section = Section.objects.create(location=location, name="A")
        stall_type = StallType.objects.create(name="Regular")
        stall = Stall.objects.create(
            section=section,
            stall_type=stall_type,
            stall_number="A-1",
            area_sqm="10.00",
            monthly_rate="1000.00",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Stall.objects.filter(pk=stall.pk).update(status="INVALID")
