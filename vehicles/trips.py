"""Сборка поездок из потока показаний скорости (PID 0D).

Правила:
- разрыв в данных > GAP — сегмент закончен (адаптер уснул / заглушили);
- скорость ~0 дольше IDLE_TIMEOUT — поездка закрыта в момент начала простоя;
- скорость > SPEED_EPS — поездка идёт, пробег интегрируется по точкам.

Функция process_readings идемпотентна: перед пересборкой все открытые
поездки машины удаляются, поэтому повторный вызов не удваивает distance_km.
"""
from datetime import timedelta

from vehicles.models import Reading, Trip

GAP = timedelta(minutes=10)          # разрыв данных — граница поездки
IDLE_TIMEOUT = timedelta(minutes=5)  # простой дольше — поездка закрыта
SPEED_EPS = 0.5                      # км/ч, погрешность датчика скорости


def _close(trip, ended_at, distance, max_speed):
    """Закрывает поездку и досчитывает агрегаты."""
    trip.ended_at = ended_at
    trip.distance_km = round(distance, 1)
    trip.max_speed = round(max_speed, 1)
    trip.duration_s = max(0, int((ended_at - trip.started_at).total_seconds()))
    if trip.duration_s > 0:
        trip.avg_speed = round(distance / (trip.duration_s / 3600), 1)
    trip.save()


def process_readings(vehicle):
    """Пересобирает состояние поездок машины по всем показаниям скорости.

    Берёт только точки новее последней закрытой поездки (фильтр в SQL —
    не тащим в память всю историю). Все открытые поездки удаляются перед
    пересборкой — это гарантирует идемпотентность: повторный вызов с теми
    же данными даёт тот же результат, а не удвоение.
    """
    last_closed = (
        Trip.objects
        .filter(vehicle=vehicle, ended_at__isnull=False)
        .order_by('-ended_at')
        .first()
    )

    qs = (
        Reading.objects
        .filter(vehicle=vehicle, pid='0D')
        .order_by('measured_at')
    )
    if last_closed is not None:
        # Фильтр по границе — в SQL, а не в Python: с ростом истории это
        # сэкономит память и время на каждом POST телеметрии.
        qs = qs.filter(measured_at__gt=last_closed.ended_at)

    points = list(qs)
    if not points:
        return

    # Ключевой фикс идемпотентности: удаляем открытые поездки, пересобираем
    # с нуля. Без этого повторный вызов прибавлял бы distance к накопленному.
    Trip.objects.filter(vehicle=vehicle, ended_at__isnull=True).delete()

    trip = None
    distance = 0.0
    max_speed = 0.0
    idle_since = None
    prev = None

    for p in points:
        gap = (p.measured_at - prev.measured_at) if prev else timedelta(0)

        # Разрыв данных: предыдущий сегмент закончен в точке prev.
        if trip is not None and gap > GAP:
            _close(trip, prev.measured_at, distance, max_speed)
            trip = None
            distance = 0.0
            max_speed = 0.0
            idle_since = None

        speed = p.value or 0.0
        moving = speed > SPEED_EPS

        if moving:
            if trip is None:
                trip = Trip.objects.create(vehicle=vehicle, started_at=p.measured_at)
                distance = 0.0
                max_speed = 0.0
            # Пробег копится только по точкам внутри текущей поездки.
            if prev is not None and trip.started_at <= prev.measured_at:
                distance += speed * (gap.total_seconds() / 3600)  # км/ч × ч
            idle_since = None
            max_speed = max(max_speed, speed)
        else:
            if trip is not None:
                if prev is not None and trip.started_at <= prev.measured_at:
                    distance += speed * (gap.total_seconds() / 3600)
                if idle_since is None:
                    idle_since = prev.measured_at if prev else p.measured_at
                if p.measured_at - idle_since >= IDLE_TIMEOUT:
                    _close(trip, idle_since, distance, max_speed)
                    trip = None
                    distance = 0.0
                    max_speed = 0.0

        prev = p

    # Хвост: поездка ещё открыта — обновить агрегаты, не закрывать.
    # duration_s и avg_speed появятся в _close при закрытии; сейчас
    # duration_s = 0 — это сигнал для приложения «поездка идёт», не баг.
    if trip is not None:
        trip.distance_km = round(distance, 1)
        trip.max_speed = round(max_speed, 1)
        trip.save()