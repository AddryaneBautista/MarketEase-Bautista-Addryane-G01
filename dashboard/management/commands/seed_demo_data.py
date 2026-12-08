from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from agreements.models import Agreement
from inspections.models import Inspection
from locations.models import Location
from payments.models import Payment
from sections.models import Section
from stall_types.models import StallType
from stalls.models import Stall
from vendors.models import Vendor
from violations.models import Violation


class Command(BaseCommand):
    help = "Creates a reusable set of demo data for testing MarketEase."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        today = timezone.localdate()

        def email_for(first_name, last_name):
            last = last_name.strip().lower().replace(" ", ".").replace("-", ".")
            first = first_name.strip().lower().replace(" ", ".").replace("-", ".")
            return f"{last}.{first}@example.com"

        users = {}
        user_specs = [
            ("castillo", "castillo.lorenzo@example.com", "Lorenzo", "Castillo",
             User.Role.ADMIN),
            ("villanueva", "villanueva.sofia@example.com", "Sofia", "Villanueva",
             User.Role.STAFF),
        ]
        vendor_names = [
            ("Maria", "Santos"), ("Juan", "Reyes"), ("Ana", "Garcia"),
            ("Carlos", "Mendoza"), ("Liza", "Torres"), ("Ramon", "Flores"),
            ("Elena", "Villar"), ("Marco", "Cruz"), ("Nina", "Ramos"),
            ("Paolo", "Lopez"), ("Jose", "Navarro"), ("Irene", "Pascual"),
            ("Teresa", "Lim"), ("Albert", "Domingo"), ("Susan", "Aquino"),
            ("Dennis", "Tan"), ("Rose", "Bautista"), ("Ben", "Salazar"),
            ("Gloria", "Castro"), ("Oscar", "De Leon"), ("Jenny", "Marquez"),
            ("Leo", "Soriano"), ("Cynthia", "Vergara"), ("Mark", "Ortega"),
        ]

        placeholder_user_updates = {
            "admin_demo": ("castillo", "Lorenzo", "Castillo",
                           "castillo.lorenzo@example.com", User.Role.ADMIN),
            "staff_demo": ("villanueva", "Sofia", "Villanueva",
                           "villanueva.sofia@example.com", User.Role.STAFF),
        }
        for i, (first_name, last_name) in enumerate(vendor_names, start=1):
            placeholder_user_updates[f"vendor{i}"] = (
                last_name.lower().replace(" ", "_").replace("-", "_"),
                first_name,
                last_name,
                email_for(first_name, last_name),
                User.Role.VENDOR,
            )
        for old_username, (new_username, first_name, last_name, email, role) in placeholder_user_updates.items():
            user = User.objects.filter(username=old_username).first()
            if user:
                user.username = new_username
                user.first_name = first_name
                user.last_name = last_name
                user.email = email
                user.role = role
                user.save()

        initial_user_updates = {
            "admin_test": ("mercado", "Andres", "Mercado",
                           "mercado.andres@example.com", User.Role.ADMIN),
            "staff_test": ("velasco", "Beatriz", "Velasco",
                           "velasco.beatriz@example.com", User.Role.STAFF),
            "vendor_test": ("espinoza", "Andrea", "Espinoza",
                            "espinoza.andrea@example.com", User.Role.VENDOR),
        }
        for old_username, (new_username, first_name, last_name, email, role) in initial_user_updates.items():
            user = User.objects.filter(username=old_username).first()
            if user:
                user.username = new_username
                user.first_name = first_name
                user.last_name = last_name
                user.email = email
                user.role = role
                user.save()

        for i, (first_name, last_name) in enumerate(vendor_names, start=1):
            user_specs.append(
                (
                    last_name.lower().replace(" ", "_").replace("-", "_"),
                    email_for(first_name, last_name),
                    first_name,
                    last_name,
                    User.Role.VENDOR,
                )
            )

        for username, email, first_name, last_name, role in user_specs:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "first_name": first_name,
                    "last_name": last_name,
                    "role": role,
                },
            )
            if not created:
                changed = False
                for field, value in (
                    ("email", email),
                    ("first_name", first_name),
                    ("last_name", last_name),
                    ("role", role),
                ):
                    if getattr(user, field) != value:
                        setattr(user, field, value)
                        changed = True
                if changed:
                    user.save()
            user.set_password("password12345")
            user.save(update_fields=["password"])
            users[username] = user

        for user in User.objects.filter(is_superuser=False).exclude(first_name="", last_name=""):
            user.email = email_for(user.first_name, user.last_name)
            user.set_password("password12345")
            user.save(update_fields=["email", "password"])

        location_specs = [
            ("Building A - Main Public Market",
             "123 Mabini Avenue, Main Public Market building."),
            ("Building B - Riverside Market Hall",
             "45 Riverside Road, ground-floor market hall."),
            ("Building C - Northside Commercial Center",
             "88 Northside Boulevard, commercial market building."),
            ("Building D - Eastside Trade Center",
             "17 East Gate Drive, multi-level trade center."),
            ("Building E - Central Arcade",
             "10 Plaza Central, covered central arcade."),
        ]
        locations = {}
        old_location_names = [
            "Main Public Market",
            "Riverside Annex",
            "Northside Market",
            "Eastside Market",
            "Central Arcade",
        ]
        for name, description in location_specs:
            location = Location.objects.filter(name=name).first()
            if location is None:
                old_name = old_location_names[len(locations)]
                location = Location.objects.filter(name=old_name).first()
            if location is None:
                location = Location.objects.create(name=name, description=description)
            else:
                location.name = name
                location.description = description
                location.save()
            locations[name] = location
        for old_name, new_name in zip(old_location_names, [name for name, _ in location_specs]):
            locations[old_name] = locations[new_name]

        stall_types = {}
        type_specs = [
            ("Regular Stall", "Standard enclosed selling space."),
            ("Food Stall", "Prepared-food and canteen stall."),
            ("Dry Goods Stall", "Clothing, household goods, and dry merchandise."),
            ("Kiosk", "Small open-front retail unit."),
        ]
        for name, description in type_specs:
            stall_types[name], _ = StallType.objects.get_or_create(
                name=name, defaults={"description": description}
            )

        section_names = {
            "Main Public Market": ["Section A", "Section B", "Section C"],
            "Riverside Annex": ["Section D", "Section E"],
            "Northside Market": ["Section F", "Section G"],
            "Eastside Market": ["Section H", "Section I"],
            "Central Arcade": ["Section J", "Section K"],
        }
        sections = {}
        for location_name, names in section_names.items():
            location = locations[location_name]
            for name in names:
                sections[f"{location_name}|{name}"], _ = (
                    Section.objects.get_or_create(
                        location=location,
                        name=name,
                    )
                )

        stall_numbers = [
            ("A-01", "Main Public Market", "Section A", "Regular Stall", "12.50", "1800"),
            ("A-02", "Main Public Market", "Section A", "Regular Stall", "12.50", "1800"),
            ("A-03", "Main Public Market", "Section A", "Food Stall", "15.00", "2200"),
            ("A-04", "Main Public Market", "Section A", "Dry Goods Stall", "10.00", "1600"),
            ("A-05", "Main Public Market", "Section A", "Kiosk", "6.00", "1200"),
            ("B-01", "Main Public Market", "Section B", "Regular Stall", "12.00", "1750"),
            ("B-02", "Main Public Market", "Section B", "Regular Stall", "12.00", "1750"),
            ("B-03", "Main Public Market", "Section B", "Food Stall", "16.00", "2300"),
            ("B-04", "Main Public Market", "Section B", "Dry Goods Stall", "11.00", "1650"),
            ("C-01", "Main Public Market", "Section C", "Regular Stall", "14.00", "1900"),
            ("C-02", "Main Public Market", "Section C", "Kiosk", "7.00", "1250"),
            ("D-01", "Riverside Annex", "Section D", "Food Stall", "16.00", "2100"),
            ("D-02", "Riverside Annex", "Section D", "Regular Stall", "13.00", "1700"),
            ("D-03", "Riverside Annex", "Section D", "Dry Goods Stall", "10.50", "1550"),
            ("E-01", "Riverside Annex", "Section E", "Regular Stall", "12.50", "1650"),
            ("E-02", "Riverside Annex", "Section E", "Kiosk", "6.50", "1150"),
            ("F-01", "Northside Market", "Section F", "Regular Stall", "13.00", "1680"),
            ("F-02", "Northside Market", "Section F", "Food Stall", "15.50", "2050"),
            ("F-03", "Northside Market", "Section F", "Dry Goods Stall", "11.00", "1580"),
            ("G-01", "Northside Market", "Section G", "Regular Stall", "14.00", "1720"),
            ("G-02", "Northside Market", "Section G", "Kiosk", "7.50", "1180"),
            ("G-03", "Northside Market", "Section G", "Dry Goods Stall", "12.00", "1600"),
            ("G-04", "Northside Market", "Section G", "Regular Stall", "13.50", "1700"),
            ("G-05", "Northside Market", "Section G", "Food Stall", "16.50", "2150"),
            ("H-01", "Eastside Market", "Section H", "Regular Stall", "13.00", "1740"),
            ("H-02", "Eastside Market", "Section H", "Food Stall", "16.00", "2180"),
            ("H-03", "Eastside Market", "Section H", "Dry Goods Stall", "11.50", "1620"),
            ("H-04", "Eastside Market", "Section H", "Kiosk", "7.00", "1190"),
            ("I-01", "Eastside Market", "Section I", "Regular Stall", "14.00", "1760"),
            ("I-02", "Eastside Market", "Section I", "Regular Stall", "12.50", "1690"),
            ("I-03", "Eastside Market", "Section I", "Food Stall", "15.50", "2120"),
            ("I-04", "Eastside Market", "Section I", "Dry Goods Stall", "10.50", "1570"),
            ("J-01", "Central Arcade", "Section J", "Regular Stall", "13.50", "1800"),
            ("J-02", "Central Arcade", "Section J", "Kiosk", "7.50", "1220"),
            ("J-03", "Central Arcade", "Section J", "Food Stall", "17.00", "2250"),
            ("J-04", "Central Arcade", "Section J", "Dry Goods Stall", "12.00", "1660"),
            ("K-01", "Central Arcade", "Section K", "Regular Stall", "14.50", "1850"),
            ("K-02", "Central Arcade", "Section K", "Regular Stall", "13.00", "1780"),
            ("K-03", "Central Arcade", "Section K", "Kiosk", "8.00", "1280"),
            ("K-04", "Central Arcade", "Section K", "Food Stall", "16.50", "2200"),
        ]
        stalls = {}
        maintenance_numbers = {"A-05", "D-03", "G-02", "H-04", "J-02", "K-03"}
        for number, location_name, section_name, type_name, area, rate in stall_numbers:
            stall, _ = Stall.objects.get_or_create(
                stall_number=number,
                defaults={
                    "section": sections[f"{location_name}|{section_name}"],
                    "stall_type": stall_types[type_name],
                    "area_sqm": Decimal(area),
                    "monthly_rate": Decimal(rate),
                    "status": Stall.MAINTENANCE if number in maintenance_numbers else Stall.AVAILABLE,
                },
            )
            if number in maintenance_numbers and stall.status != Stall.MAINTENANCE:
                stall.status = Stall.MAINTENANCE
                stall.save(update_fields=["status"])
            stalls[number] = stall

        vendor_specs = [
            ("Maria", "Santos", "Santos Fresh Produce", "09171234501", "12 Mabini St."),
            ("Juan", "Reyes", "Reyes Rice & Grains", "09171234502", "18 Rizal Ave."),
            ("Ana", "Garcia", "Garcia Dry Goods", "09171234503", "25 Luna St."),
            ("Carlos", "Mendoza", "Mendoza Meat Shop", "09171234504", "7 Bonifacio Rd."),
            ("Liza", "Torres", "Torres Seafood", "09171234505", "31 Market Road"),
            ("Ramon", "Flores", "Flores Street Snacks", "09171234506", "9 Quezon Blvd."),
            ("Elena", "Villar", "Villar General Merchandise", "09171234507", "44 Del Pilar St."),
            ("Marco", "Cruz", "Cruz Kitchen", "09171234508", "16 Burgos Ave."),
            ("Nina", "Ramos", "Ramos Home Supplies", "09171234509", "20 P. Zamora St."),
            ("Paolo", "Lopez", "Lopez Fruit Stand", "09171234510", "33 Roxas St."),
            ("Jose", "Navarro", "Navarro Hardware", "09171234511", "52 Magsaysay Rd."),
            ("Irene", "Pascual", "Pascual Bakeshop", "09171234512", "8 MacArthur St."),
            ("Teresa", "Lim", "Lim Clothing", "09171234513", "61 Mabini St."),
            ("Albert", "Domingo", "Domingo Poultry", "09171234514", "14 Bagong Silang Rd."),
            ("Susan", "Aquino", "Aquino Flowers", "09171234515", "27 Floral Ave."),
            ("Dennis", "Tan", "Tan Grocery", "09171234516", "38 Central Market"),
            ("Rose", "Bautista", "Bautista Fabric", "09171234517", "73 Laurel St."),
            ("Ben", "Salazar", "Salazar Refreshments", "09171234518", "19 Jones Ave."),
            ("Gloria", "Castro", "Castro Bakery", "09171234519", "22 Loyola St."),
            ("Oscar", "De Leon", "De Leon Electronics", "09171234520", "46 Taft Ave."),
            ("Jenny", "Marquez", "Marquez Beauty Supplies", "09171234521", "11 Emerald St."),
            ("Leo", "Soriano", "Soriano Fish Market", "09171234522", "57 Pier Road"),
            ("Cynthia", "Vergara", "Vergara Crafts", "09171234523", "34 Heritage Ave."),
            ("Mark", "Ortega", "Ortega Auto Parts", "09171234524", "81 Industrial Rd."),
        ]
        vendors = []
        for i, spec in enumerate(vendor_specs):
            first, last, business, contact, address = spec
            linked_username = last.lower().replace(" ", "_").replace("-", "_")
            linked_user = users[linked_username] if i < 24 else None
            vendor, created = Vendor.objects.get_or_create(
                contact_number=contact,
                defaults={
                    "user": linked_user,
                    "first_name": first,
                    "last_name": last,
                    "business_name": business,
                    "address": address,
                    "is_active": True,
                },
            )
            if not created:
                vendor.user = linked_user
                vendor.first_name = first
                vendor.last_name = last
                vendor.business_name = business
                vendor.address = address
                vendor.is_active = True
                vendor.save()
            vendors.append(vendor)

        staff = users["villanueva"]
        agreement_specs = [
            ("A-01", vendors[0], 0, 12, Agreement.ACTIVE),
            ("A-02", vendors[1], 0, 12, Agreement.ACTIVE),
            ("A-03", vendors[5], -1, 11, Agreement.ACTIVE),
            ("B-01", vendors[2], 0, 12, Agreement.ACTIVE),
            ("B-03", vendors[7], -2, 10, Agreement.ACTIVE),
            ("D-01", vendors[4], -1, 11, Agreement.ACTIVE),
            ("F-01", vendors[9], -3, 9, Agreement.ACTIVE),
            ("G-01", vendors[6], 0, 12, Agreement.ACTIVE),
            ("C-01", vendors[3], -12, -2, Agreement.EXPIRED),
            ("C-02", vendors[8], -10, -4, Agreement.TERMINATED),
            ("E-01", vendors[10], -8, -2, Agreement.EXPIRED),
            ("F-02", vendors[11], -6, -1, Agreement.EXPIRED),
            ("H-01", vendors[12], 0, 12, Agreement.ACTIVE),
            ("H-02", vendors[13], -1, 11, Agreement.ACTIVE),
            ("H-03", vendors[14], -2, 10, Agreement.ACTIVE),
            ("I-01", vendors[15], 0, 12, Agreement.ACTIVE),
            ("I-02", vendors[16], -3, 9, Agreement.ACTIVE),
            ("I-03", vendors[17], -1, 11, Agreement.ACTIVE),
            ("J-01", vendors[18], 0, 12, Agreement.ACTIVE),
            ("J-03", vendors[19], -2, 10, Agreement.ACTIVE),
            ("J-04", vendors[20], -1, 11, Agreement.ACTIVE),
            ("K-01", vendors[21], 0, 12, Agreement.ACTIVE),
            ("K-02", vendors[22], -2, 10, Agreement.ACTIVE),
            ("K-04", vendors[23], -1, 11, Agreement.ACTIVE),
        ]
        spec_ranges = {}
        for stall_number, vendor, start_months, end_months, status in agreement_specs:
            start = today + timedelta(days=28 * start_months)
            end = today + timedelta(days=28 * end_months)
            spec_ranges.setdefault(stall_number, []).append((start, end, vendor.last_name))
        for stall_number, ranges in spec_ranges.items():
            ordered = sorted(ranges)
            for previous, current in zip(ordered, ordered[1:]):
                if current[0] <= previous[1]:
                    raise CommandError(
                        f"Seed agreement dates overlap on stall {stall_number}: "
                        f"{previous} and {current}"
                    )
        agreements = []
        for stall_number, vendor, start_months, end_months, status in agreement_specs:
            stall = stalls[stall_number]
            start = today + timedelta(days=28 * start_months)
            end = today + timedelta(days=28 * end_months)
            agreement = Agreement.objects.filter(
                vendor=vendor, stall=stall
            ).order_by("-pk").first()
            if agreement is None:
                agreement = Agreement.objects.create(
                    vendor=vendor,
                    stall=stall,
                    created_by=staff,
                    start_date=start,
                    end_date=end,
                    monthly_rate=stall.monthly_rate,
                    status=status,
                )
            else:
                agreement.created_by = staff
                agreement.start_date = start
                agreement.end_date = end
                agreement.monthly_rate = stall.monthly_rate
                agreement.status = status
                agreement.save()
            if status == Agreement.ACTIVE:
                stall.status = Stall.OCCUPIED
                stall.save(update_fields=["status"])
            elif stall.status == Stall.OCCUPIED:
                stall.status = Stall.AVAILABLE
                stall.save(update_fields=["status"])
            agreements.append(agreement)

        inspector = users["villanueva"]
        inspection_specs = [
            ("A-01", 2, Inspection.PASSED, "General sanitation and equipment condition are good."),
            ("A-02", 5, Inspection.PASSED, "Clean stall; permits and product labels verified."),
            ("A-03", 9, Inspection.FOLLOW_UP, "Drainage area needs cleaning before final approval."),
            ("B-01", 12, Inspection.PASSED, "No violations found."),
            ("B-03", 16, Inspection.FAILED, "Expired food handling materials and poor waste segregation."),
            ("D-01", 20, Inspection.PASSED, "Fire extinguisher and food storage comply with standards."),
            ("F-01", 24, Inspection.FOLLOW_UP, "Electrical cable needs to be secured."),
            ("G-01", 28, Inspection.PASSED, "Walkway clear and merchandise properly covered."),
            ("H-01", 4, Inspection.PASSED, "Counter area is clean and merchandise labels are complete."),
            ("H-02", 7, Inspection.FAILED, "Cooking area lacks adequate waste separation."),
            ("I-01", 11, Inspection.PASSED, "All required stall documents were verified."),
            ("I-03", 15, Inspection.FOLLOW_UP, "Ventilation ducting needs a safety correction."),
            ("J-01", 18, Inspection.PASSED, "Passageway, flooring, and storage are acceptable."),
            ("J-03", 22, Inspection.FAILED, "Fire equipment access is blocked by supplies."),
            ("K-01", 26, Inspection.PASSED, "General sanitation standards are satisfied."),
            ("K-04", 30, Inspection.FOLLOW_UP, "Grease trap cleaning certificate is missing."),
        ]
        inspections = []
        for stall_number, days_ago, result, findings in inspection_specs:
            stall = stalls[stall_number]
            inspection_date = today - timedelta(days=days_ago)
            inspection = Inspection.objects.filter(
                stall=stall, inspection_date=inspection_date
            ).first()
            if inspection is None:
                inspection = Inspection.objects.create(
                    stall=stall,
                    inspector=inspector,
                    inspection_date=inspection_date,
                    findings=findings,
                    result=result,
                )
            else:
                inspection.inspector = inspector
                inspection.findings = findings
                inspection.result = result
                inspection.save()
            inspections.append(inspection)

        payment_agreements = [a for a in agreements if a.status == Agreement.ACTIVE]
        for index, agreement in enumerate(payment_agreements):
            for offset in range(6):
                month = (today.replace(day=1) - timedelta(days=28 * offset))
                month = month.replace(day=1)
                due_date = month.replace(day=min(10, month.day))
                existing = Payment.objects.filter(
                    agreement=agreement, billing_month=month
                ).first()
                if existing is not None:
                    continue
                state = (offset + index) % 6
                if state == 0:
                    paid, status_day_offset = agreement.monthly_rate, -2
                elif state == 1:
                    paid, status_day_offset = Decimal("0.00"), 2
                elif state == 2:
                    paid, status_day_offset = agreement.monthly_rate / 2, 5
                elif state == 3:
                    paid, status_day_offset = Decimal("0.00"), -30
                elif state == 4:
                    paid, status_day_offset = agreement.monthly_rate, -5
                else:
                    paid, status_day_offset = Decimal("0.00"), 8
                payment_date = (
                    month + timedelta(days=5)
                    if paid > 0
                    else None
                )
                Payment.objects.create(
                    agreement=agreement,
                    received_by=staff if paid > 0 else None,
                    billing_month=month,
                    due_date=month + timedelta(days=10),
                    payment_date=payment_date,
                    amount_due=agreement.monthly_rate,
                    amount_paid=paid,
                )

        violation_specs = [
            (vendors[5], "A-03", inspections[2], "Improper waste segregation", 500),
            (vendors[7], "B-03", inspections[4], "Expired food handling permit", 1000),
            (vendors[9], "F-01", inspections[6], "Obstructed emergency walkway", 750),
            (vendors[6], "G-01", None, "Unapproved merchandise display", 300),
            (vendors[1], "A-02", None, "Unclean stall flooring", 250),
            (vendors[2], "B-01", None, "Unauthorized electrical extension", 400),
            (vendors[12], "H-01", inspections[8], "Incorrect merchandise category labeling", 350),
            (vendors[13], "H-02", inspections[9], "Blocked emergency aisle", 800),
            (vendors[14], "H-03", None, "Improper storage of perishables", 650),
            (vendors[15], "I-01", inspections[10], "Missing stall sign permit", 200),
            (vendors[17], "I-03", inspections[11], "Inadequate kitchen ventilation", 900),
            (vendors[18], "J-01", inspections[12], "Excessive outdoor display", 450),
            (vendors[19], "J-03", inspections[13], "Expired fire safety inspection tag", 1100),
            (vendors[21], "K-01", inspections[14], "Uncleared waste receptacle", 300),
            (vendors[23], "K-04", inspections[15], "Missing grease trap maintenance record", 700),
        ]
        for i, (vendor, stall_number, inspection, description, fine) in enumerate(violation_specs):
            Violation.objects.get_or_create(
                vendor=vendor,
                stall=stalls[stall_number],
                description=description,
                defaults={
                    "inspection": inspection,
                    "violation_date": today - timedelta(days=30 - i * 4),
                    "fine_amount": Decimal(str(fine)),
                    "status": Violation.RESOLVED if i in (3, 5) else Violation.OPEN,
                },
            )

        overlap_found = []
        for stall in Stall.objects.all():
            ranges = list(
                stall.agreements.values_list(
                    "id", "start_date", "end_date"
                ).order_by("start_date", "end_date")
            )
            for previous, current in zip(ranges, ranges[1:]):
                if current[1] <= previous[2]:
                    overlap_found.append(
                        f"stall {stall.stall_number}: agreement #{previous[0]} "
                        f"({previous[1]}-{previous[2]}) overlaps "
                        f"agreement #{current[0]} ({current[1]}-{current[2]})"
                    )
        if overlap_found:
            raise CommandError("Agreement date overlaps found:\n" + "\n".join(overlap_found))

        Payment.refresh_overdue(today)
        Agreement.expire_past_due(today)

        self.stdout.write(self.style.SUCCESS(
            "Demo data is ready. Login credentials:\n"
            "  castillo / password12345 (Administrator)\n"
            "  villanueva / password12345 (Staff)\n"
            "  santos, reyes, garcia, and the remaining last-name usernames / password12345 (Vendors)"
        ))
