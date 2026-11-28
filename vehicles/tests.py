"""Тесты сборки поездок и клиентского API (машины, адаптеры)."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import Adapter, Reading, Trip, Vehicle
from .trips import process_readings


class TripBuilderTest(TestCase):
    """Правила сборки поездок и идемпотентность."""

    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='test_client', password='x')
        self.vehicle = Vehicle.objects.create(
            owner=self.user, make='Lada', model='Vesta', year=2020,
        )

    def _feed(self, start, speeds, step_s=5):
        Reading.objects.bulk_create([
            Reading(
                vehicle=self.vehicle, pid='0D', value=s,
                measured_at=start + timedelta(seconds=i * step_s),
            )
            for i, s in enumerate(speeds)
        ])

    def test_idle_timeout_closes_trip(self):
        t0 = timezone.now() - timedelta(hours=1)
        self._feed(t0, [60.0] * 120)
        self._feed(t0 + timedelta(minutes=10), [0.0] * 72)

        process_readings(self.vehicle)

        trips = Trip.objects.filter(vehicle=self.vehicle)
        self.assertEqual(trips.count(), 1)
        trip = trips.first()
        self.assertIsNotNone(trip.ended_at)
        self.assertTrue(590 <= trip.duration_s <= 600)
        self.assertTrue(9.5 <= trip.distance_km <= 10.0)
        self.assertAlmostEqual(trip.max_speed, 60.0, places=1)

    def test_gap_splits_trips(self):
        t0 = timezone.now() - timedelta(hours=2)
        self._feed(t0, [80.0] * 10)
        Reading.objects.create(
            vehicle=self.vehicle, pid='0D', value=80.0,
            measured_at=t0 + timedelta(minutes=25),
        )

        process_readings(self.vehicle)

        self.assertEqual(Trip.objects.filter(vehicle=self.vehicle).count(), 2)

    def test_process_readings_is_idempotent_for_open_trip(self):
        t0 = timezone.now() - timedelta(minutes=3)
        self._feed(t0, [60.0] * 24)

        process_readings(self.vehicle)
        trip_after_first = Trip.objects.get(
            vehicle=self.vehicle, ended_at__isnull=True,
        )
        distance_after_first = trip_after_first.distance_km
        pk_after_first = trip_after_first.pk

        process_readings(self.vehicle)
        trip_after_second = Trip.objects.get(
            vehicle=self.vehicle, ended_at__isnull=True,
        )

        self.assertEqual(distance_after_first, trip_after_second.distance_km)
        self.assertGreater(distance_after_first, 0)
        self.assertNotEqual(pk_after_first, trip_after_second.pk)

    def test_empty_readings_no_trip(self):
        process_readings(self.vehicle)
        self.assertEqual(Trip.objects.filter(vehicle=self.vehicle).count(), 0)


class MyVehiclesAPITest(APITestCase):
    """GET /api/vehicles/ — только свои машины, только для авторизованных."""

    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='u1', password='pass12345')
        self.other = User.objects.create_user(username='u2', password='pass12345')
        self.my_vehicle = Vehicle.objects.create(owner=self.user, make='Lada', model='Vesta')
        Vehicle.objects.create(owner=self.other, make='Kia', model='Rio')

    def test_requires_auth(self):
        resp = self.client.get('/api/vehicles/')
        self.assertEqual(resp.status_code, 401)

    def test_lists_only_own_vehicles(self):
        self.client.force_authenticate(user=self.user)
        resp = self.client.get('/api/vehicles/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]['id'], self.my_vehicle.id)


class BindAdapterAPITest(APITestCase):
    """POST /api/vehicles/adapters/bind/ — сценарии привязки."""

    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='u1', password='pass12345')
        self.other = User.objects.create_user(username='u2', password='pass12345')
        self.vehicle = Vehicle.objects.create(owner=self.user, make='Lada', model='Vesta')
        self.other_vehicle = Vehicle.objects.create(owner=self.other, make='Kia', model='Rio')
        self.adapter = Adapter.objects.create(
            device_id='DEV-001', secret='secret123', is_active=True,
        )
        self.client.force_authenticate(user=self.user)

    def test_bind_success(self):
        resp = self.client.post('/api/vehicles/adapters/bind/', {
            'device_id': 'DEV-001', 'secret': 'secret123',
            'vehicle_id': self.vehicle.id,
        })
        self.assertEqual(resp.status_code, 201)
        self.adapter.refresh_from_db()
        self.assertEqual(self.adapter.vehicle, self.vehicle)

    def test_bind_wrong_secret(self):
        resp = self.client.post('/api/vehicles/adapters/bind/', {
            'device_id': 'DEV-001', 'secret': 'wrong',
            'vehicle_id': self.vehicle.id,
        })
        self.assertEqual(resp.status_code, 400)
        self.adapter.refresh_from_db()
        self.assertIsNone(self.adapter.vehicle)

    def test_bind_other_users_vehicle(self):
        resp = self.client.post('/api/vehicles/adapters/bind/', {
            'device_id': 'DEV-001', 'secret': 'secret123',
            'vehicle_id': self.other_vehicle.id,
        })
        self.assertEqual(resp.status_code, 400)

    def test_bind_already_bound(self):
        self.adapter.vehicle = self.other_vehicle
        self.adapter.save()
        resp = self.client.post('/api/vehicles/adapters/bind/', {
            'device_id': 'DEV-001', 'secret': 'secret123',
            'vehicle_id': self.vehicle.id,
        })
        self.assertEqual(resp.status_code, 400)

    def test_bind_vehicle_already_has_adapter(self):
        """Вторая привязка к машине с адаптером → 400, не 500 (IntegrityError)."""
        # Первый адаптер уже привязан к self.vehicle
        self.adapter.vehicle = self.vehicle
        self.adapter.save()

        # Создаём второй адаптер и пытаемся привязать к той же машине
        second_adapter = Adapter.objects.create(
            device_id='DEV-002', secret='secret456', is_active=True,
        )
        resp = self.client.post('/api/vehicles/adapters/bind/', {
            'device_id': 'DEV-002', 'secret': 'secret456',
            'vehicle_id': self.vehicle.id,
        })
        self.assertEqual(resp.status_code, 400)
        self.assertIn('vehicle_id', resp.data)
        second_adapter.refresh_from_db()
        self.assertIsNone(second_adapter.vehicle)