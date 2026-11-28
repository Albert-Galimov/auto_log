"""Тесты сборки поездок из потока скорости."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from .models import Reading, Trip, Vehicle
from .trips import process_readings


class TripBuilderTest(TestCase):
    """Проверяет правила сборки поездок и идемпотентность."""

    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='test_client', password='x')
        self.vehicle = Vehicle.objects.create(
            owner=self.user, make='Lada', model='Vesta', year=2020,
        )

    def _feed(self, start, speeds, step_s=5):
        """Создаёт показания скорости с шагом step_s секунд."""
        Reading.objects.bulk_create([
            Reading(
                vehicle=self.vehicle,
                pid='0D',
                value=s,
                measured_at=start + timedelta(seconds=i * step_s),
            )
            for i, s in enumerate(speeds)
        ])

    def test_idle_timeout_closes_trip(self):
        """Поездка закрывается таймаутом простоя, duration ≈ 595 с, distance ≈ 9.9 км."""
        t0 = timezone.now() - timedelta(hours=1)
        self._feed(t0, [60.0] * 120)                        # 10 минут движения
        self._feed(t0 + timedelta(minutes=10), [0.0] * 72)  # 6 минут простоя

        process_readings(self.vehicle)

        trips = Trip.objects.filter(vehicle=self.vehicle)
        self.assertEqual(trips.count(), 1)
        trip = trips.first()
        self.assertIsNotNone(trip.ended_at)
        self.assertTrue(590 <= trip.duration_s <= 600)
        self.assertTrue(9.5 <= trip.distance_km <= 10.0)
        self.assertAlmostEqual(trip.max_speed, 60.0, places=1)

    def test_gap_splits_trips(self):
        """Разрыв данных > GAP создаёт две поездки."""
        t0 = timezone.now() - timedelta(hours=2)
        self._feed(t0, [80.0] * 10)                        # короткий отрезок
        # Одиночная точка через 15 минут после паузы — разрыв > 10 минут
        Reading.objects.create(
            vehicle=self.vehicle, pid='0D', value=80.0,
            measured_at=t0 + timedelta(minutes=25),
        )

        process_readings(self.vehicle)

        self.assertEqual(Trip.objects.filter(vehicle=self.vehicle).count(), 2)

    def test_process_readings_is_idempotent_for_open_trip(self):
        """Повторный вызов на открытой поездке не удваивает distance_km.

        Внутри второго вызова открытая поездка удаляется и создаётся заново —
        поэтому нельзя держать ссылку на старый объект, надо перечитывать из БД.
        """
        t0 = timezone.now() - timedelta(minutes=3)
        # 2 минуты движения — меньше IDLE_TIMEOUT, поездка останется открытой
        self._feed(t0, [60.0] * 24)  # 24 точки × 5 с = 120 с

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
        distance_after_second = trip_after_second.distance_km

        # Ключевое: distance не удвоился
        self.assertEqual(distance_after_first, distance_after_second)
        self.assertGreater(distance_after_first, 0)
        # Побочный факт: поездка пересоздана (pk другой) — это ожидаемо
        self.assertNotEqual(pk_after_first, trip_after_second.pk)

    def test_empty_readings_no_trip(self):
        """Без показаний скорости поездок не создаётся."""
        process_readings(self.vehicle)
        self.assertEqual(Trip.objects.filter(vehicle=self.vehicle).count(), 0)