import datetime
from django.core.management.base import BaseCommand
from django.utils import timezone

from hms_core.models import CustomUser, Patient
from scheduling_queues.models import (
    ResourceSchedule, DayOfWeek, BookingChannel,
    AppointmentType, TokenPriority
)
from scheduling_queues.services import SchedulingService, QueueService


class Command(BaseCommand):
    help = "Seeds doctor rosters, generates bookable slots, bookings, and waiting room tokens"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE(">>> Seeding scheduling_queues rosters and slot inventory..."))

        doctors = CustomUser.objects.filter(groups__name="Physician / Specialist")
        if not doctors.exists():
            doctors = CustomUser.objects.filter(is_staff=True)

        if not doctors.exists():
            self.stdout.write(self.style.WARNING("No clinical doctors found to seed."))
            return

        today = timezone.now().date()
        doc = doctors.first()

        # 1. Establish weekly schedules for Monday through Friday
        rooms = ["Consultation Suite 1", "Cardiology Clinic Room A", "General OPD Suite 2"]
        departments = ["Internal Medicine", "General Outpatient (OPD)", "Cardiology"]

        for day_val, day_name in [(0, 'Monday'), (1, 'Tuesday'), (2, 'Wednesday'), (3, 'Thursday'), (4, 'Friday')]:
            sch, created = ResourceSchedule.objects.get_or_create(
                practitioner=doc,
                day_of_week=day_val,
                defaults={
                    'clinic_room': rooms[day_val % len(rooms)],
                    'department': departments[day_val % len(departments)],
                    'start_time': datetime.time(8, 30),
                    'end_time': datetime.time(16, 30),
                    'slot_duration_minutes': 30,
                    'max_patients_per_slot': 1,
                    'is_active': True
                }
            )
            # Expand slots for the next 14 days
            slots_created = SchedulingService.generate_slots_for_schedule(
                sch, today, today + datetime.timedelta(days=14)
            )
            self.stdout.write(f"Roster for {day_name}: {slots_created} slots generated.")

        # 2. Book sample appointment
        patients = Patient.objects.all()
        if patients.exists():
            patient = patients.first()
            first_slot = doc.appointment_slots.filter(
                date=today, status='AVAILABLE'
            ).first()
            if first_slot:
                booking = SchedulingService.book_appointment(
                    patient=patient,
                    slot_id=first_slot.id,
                    appointment_type=AppointmentType.IN_PERSON,
                    channel=BookingChannel.RECEPTION_DESK,
                    chief_complaint="Routine clinical review and blood pressure check",
                    user=doc
                )
                self.stdout.write(self.style.SUCCESS(f"Sample booking created: {booking.booking_reference} for {patient.full_name}"))

                # Issue token for today's appointment
                token = QueueService.issue_token(
                    patient=patient,
                    booking=booking,
                    practitioner=doc,
                    department="General Outpatient (OPD)",
                    room_number="Room 101",
                    priority=TokenPriority.NORMAL
                )
                self.stdout.write(self.style.SUCCESS(f"Queue token issued: {token.token_number}"))

            if patients.count() > 1:
                p2 = patients[1]
                em_token = QueueService.issue_token(
                    patient=p2,
                    practitioner=doc,
                    department="Emergency Trauma Unit",
                    room_number="Bay 1",
                    priority=TokenPriority.EMERGENCY
                )
                self.stdout.write(self.style.SUCCESS(f"Emergency queue token issued: {em_token.token_number}"))

        self.stdout.write(self.style.SUCCESS(">>> Successfully seeded scheduling_queues module!"))
