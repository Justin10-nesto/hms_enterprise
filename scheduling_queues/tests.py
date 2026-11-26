import datetime
from decimal import Decimal
from django.test import TestCase, Client
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.utils import timezone

from hms_core.models import CustomUser, Patient
from scheduling_queues.models import (
    ResourceSchedule, AppointmentSlot, SlotStatus,
    Booking, BookingStatus, BookingChannel, AppointmentType,
    QueueToken, TokenPriority, TokenStatus,
    WaitlistEntry, WaitlistStatus
)
from scheduling_queues.services import SchedulingService, QueueService


class SchedulingQueuesTestCase(TestCase):
    def setUp(self):
        # 1. Staff and Patient Users
        self.doc_group = Group.objects.create(name="Physician / Specialist")
        self.doctor = CustomUser.objects.create_user(
            username="dr.stephen",
            password="password123",
            first_name="Stephen",
            last_name="Strange",
            department="Neurology",
            designation="Consultant Neurosurgeon",
            employee_id="DOC-NEURO-01"
        )
        self.doctor.groups.add(self.doc_group)

        self.patient = Patient.objects.create(
            mrn="MRN-2026-TEST01",
            first_name="Peter",
            last_name="Parker",
            phone="0711002233",
            gender="M"
        )

        self.client = Client()

    def test_resource_schedule_and_slot_generation(self):
        """Test recurring roster schedule creation and expanding into granular slots"""
        today = timezone.now().date()
        schedule = ResourceSchedule.objects.create(
            practitioner=self.doctor,
            clinic_room="Neuro Suite 1",
            department="Neurology",
            day_of_week=today.weekday(),  # Today's day of week
            start_time=datetime.time(9, 0),
            end_time=datetime.time(11, 0),
            slot_duration_minutes=30,
            max_patients_per_slot=1
        )
        self.assertTrue(schedule.is_active)

        # Generate slots for today
        count = SchedulingService.generate_slots_for_schedule(schedule, today, today)
        # 9:00 to 11:00 with 30 min duration = 4 slots (9:00, 9:30, 10:00, 10:30)
        self.assertEqual(count, 4)
        slots = AppointmentSlot.objects.filter(practitioner=self.doctor, date=today)
        self.assertEqual(slots.count(), 4)
        first_slot = slots.first()
        self.assertEqual(first_slot.start_time, datetime.time(9, 0))
        self.assertEqual(first_slot.end_time, datetime.time(9, 30))
        self.assertTrue(first_slot.is_available)

    def test_high_concurrency_booking_and_locks(self):
        """Test atomic slot locking and double-booking prevention"""
        today = timezone.now().date()
        slot = AppointmentSlot.objects.create(
            practitioner=self.doctor,
            date=today,
            start_time=datetime.time(14, 0),
            end_time=datetime.time(14, 30),
            max_capacity=1,
            booked_count=0,
            status=SlotStatus.AVAILABLE
        )

        # 1. Book slot for Peter Parker
        booking = SchedulingService.book_appointment(
            patient=self.patient,
            slot_id=slot.id,
            appointment_type=AppointmentType.IN_PERSON,
            channel=BookingChannel.ONLINE_PORTAL,
            chief_complaint="Severe migraine",
            user=self.doctor
        )
        self.assertEqual(booking.status, BookingStatus.CONFIRMED)
        self.assertTrue(booking.booking_reference.startswith("BK-"))

        slot.refresh_from_db()
        self.assertEqual(slot.booked_count, 1)
        self.assertEqual(slot.status, SlotStatus.BOOKED)
        self.assertFalse(slot.is_available)

        # 2. Concurrent second booking attempt must fail
        patient2 = Patient.objects.create(
            mrn="MRN-2026-TEST02", first_name="Mary", last_name="Jane", phone="0722334455"
        )
        with self.assertRaises(ValidationError):
            SchedulingService.book_appointment(
                patient=patient2,
                slot_id=slot.id,
                appointment_type=AppointmentType.IN_PERSON,
                channel=BookingChannel.RECEPTION_DESK
            )

    def test_reschedule_and_cancellation_with_waitlist(self):
        """Test slot relocation and automated waitlist promotion upon cancellation"""
        today = timezone.now().date()
        slot1 = AppointmentSlot.objects.create(
            practitioner=self.doctor, date=today,
            start_time=datetime.time(10, 0), end_time=datetime.time(10, 30),
            max_capacity=1, booked_count=0, status=SlotStatus.AVAILABLE
        )
        slot2 = AppointmentSlot.objects.create(
            practitioner=self.doctor, date=today,
            start_time=datetime.time(11, 0), end_time=datetime.time(11, 30),
            max_capacity=1, booked_count=0, status=SlotStatus.AVAILABLE
        )

        # Book slot1
        booking = SchedulingService.book_appointment(self.patient, slot1.id)

        # Create waitlist entry for another patient on the same date
        waitlist_patient = Patient.objects.create(
            mrn="MRN-2026-WL", first_name="Harry", last_name="Osborn", phone="0733445566"
        )
        wl = WaitlistEntry.objects.create(
            patient=waitlist_patient,
            practitioner=self.doctor,
            preferred_date=today,
            priority='URGENT',
            status=WaitlistStatus.PENDING
        )

        # Reschedule to slot2
        SchedulingService.reschedule_appointment(booking, slot2.id)
        slot1.refresh_from_db()
        slot2.refresh_from_db()
        self.assertEqual(slot1.booked_count, 0)
        self.assertEqual(slot1.status, SlotStatus.AVAILABLE)
        self.assertEqual(slot2.booked_count, 1)
        self.assertEqual(slot2.status, SlotStatus.BOOKED)

        # Cancel booking on slot2 -> Waitlist entry should be automatically promoted to OFFERED
        SchedulingService.cancel_appointment(booking, reason="Patient travelling")
        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.CANCELLED)
        slot2.refresh_from_db()
        self.assertEqual(slot2.booked_count, 0)
        self.assertEqual(slot2.status, SlotStatus.AVAILABLE)

        wl.refresh_from_db()
        self.assertEqual(wl.status, WaitlistStatus.OFFERED)

    def test_queue_tokens_and_calling_workstation(self):
        """Test waiting room sequential token issuance and clinician call console"""
        today = timezone.now().date()
        # Issue normal token
        token1 = QueueService.issue_token(
            patient=self.patient,
            practitioner=self.doctor,
            department="Neurology Suite",
            room_number="Room 101",
            priority=TokenPriority.NORMAL
        )
        self.assertEqual(token1.token_number, "A-001")
        self.assertEqual(token1.status, TokenStatus.ISSUED)

        # Issue emergency token -> should get E- prefix and jump queue
        emergency_patient = Patient.objects.create(
            mrn="MRN-EMERGENCY", first_name="Gwen", last_name="Stacy", phone="0799001122"
        )
        token_em = QueueService.issue_token(
            patient=emergency_patient,
            practitioner=self.doctor,
            department="Neurology Suite",
            room_number="Room 101",
            priority=TokenPriority.EMERGENCY
        )
        self.assertEqual(token_em.token_number, "E-001")

        # Calling next token must pick EMERGENCY token first
        called = QueueService.call_next_token(
            practitioner=self.doctor,
            room_number="Room 101",
            user=self.doctor
        )
        self.assertEqual(called.id, token_em.id)
        self.assertEqual(called.status, TokenStatus.CALLED)
        self.assertIsNotNone(called.called_at)

        # Calling again picks normal token
        called2 = QueueService.call_next_token(
            practitioner=self.doctor,
            room_number="Room 101",
            user=self.doctor
        )
        self.assertEqual(called2.id, token1.id)
        self.assertEqual(called2.status, TokenStatus.CALLED)

    def test_live_tv_display_and_json_api(self):
        """Test public lobby TV digital signage board and live JSON polling"""
        # Issue and call token
        token = QueueService.issue_token(
            patient=self.patient,
            practitioner=self.doctor,
            department="OPD",
            room_number="Station 3"
        )
        token.mark_called(room_number="Station 3", user=self.doctor)

        # TV View
        tv_resp = self.client.get("/scheduling/live-display/")
        self.assertEqual(tv_resp.status_code, 200)
        self.assertContains(tv_resp, token.token_number)
        self.assertContains(tv_resp, "Station 3")

        # JSON Polling API
        api_resp = self.client.get("/scheduling/api/queue-state/")
        self.assertEqual(api_resp.status_code, 200)
        data = api_resp.json()
        self.assertIn('currently_called', data)
        self.assertIn('waiting_count', data)
        self.assertEqual(data['currently_called'][0]['token_number'], token.token_number)

    def test_views_and_access_control(self):
        """Test view access, booking detail, workstation, and rosters"""
        self.client.force_login(self.doctor)

        # Booking list view
        resp = self.client.get("/scheduling/appointments/")
        self.assertEqual(resp.status_code, 200)

        # Rosters view
        resp_roster = self.client.get("/scheduling/rosters/")
        self.assertEqual(resp_roster.status_code, 200)

        # Workstation view
        resp_ws = self.client.get("/scheduling/queue/workstation/")
        self.assertEqual(resp_ws.status_code, 200)

        # Queue dashboard
        resp_qd = self.client.get("/scheduling/queue/")
        self.assertEqual(resp_qd.status_code, 200)
