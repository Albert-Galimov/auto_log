"""Модели автомобилей, адаптеров, телеметрии и поездок."""
from django.conf import settings
from django.db import models


class Vehicle(models.Model):
    """Автомобиль. История переживает удаление аккаунта: бесхозную машину
    (owner=None) новый владелец может принять по VIN."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,        # удалили юзера — машина и история остались
        related_name='vehicles',
        verbose_name='Владелец',
    )
    vin = models.CharField('VIN', max_length=32, blank=True)  # не обязателен на пилоте
    make = models.CharField('Марка', max_length=50)
    model = models.CharField('Модель', max_length=50)
    year = models.PositiveSmallIntegerField('Год выпуска', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Автомобиль'
        verbose_name_plural = 'Автомобили'

    def __str__(self):
        """«Lada Vesta (ivanov)» / «Lada Vesta (без владельца)»."""
        return f'{self.make} {self.model} ({self.owner or "без владельца"})'


class Adapter(models.Model):
    """OBD-II адаптер; может лежать на складе без машины (OneToOne nullable)."""

    class Kind(models.TextChoices):
        OURS = 'ours', 'Фирменный (с буфером)'
        OWN = 'own', 'Собственный (ELM327 клиента)'

    device_id = models.CharField('ID устройства', max_length=32, unique=True)
    secret = models.CharField('Секрет', max_length=64)  # пока открытый текст; хэш — на этапе API
    firmware = models.CharField('Прошивка', max_length=16, default='0.1.0')
    vehicle = models.OneToOneField(
        Vehicle,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='adapter',
        verbose_name='Автомобиль',
    )
    is_active = models.BooleanField('Активен', default=True)

    kind = models.CharField(
        'Тип адаптера',
        max_length=4,
        choices=Kind.choices,
        default=Kind.OURS,
        help_text=(
            'Собственный адаптер клиента не пишет данные сам: '
            'запись идёт только при открытом приложении.'
        ),
    )

    class Meta:
        verbose_name = 'Адаптер'
        verbose_name_plural = 'Адаптеры'

    def __str__(self):
        """«Adapter DEV-001»."""
        return f'Adapter {self.device_id}'


class Reading(models.Model):
    """Одно показание одного параметра (PID) в один момент времени."""

    vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.CASCADE,
        related_name='readings',
        verbose_name='Автомобиль',
    )
    # PID — код параметра OBD-II: '0C' = обороты, '05' = температура ОЖ, '0D' = скорость.
    pid = models.CharField('PID', max_length=8)
    value = models.FloatField('Значение')
    # Время ИЗ адаптера: буфер может лежать в устройстве часы, серверное время «съехало» бы.
    measured_at = models.DateTimeField('Время измерения (из адаптера)', db_index=True)
    uploaded_at = models.DateTimeField('Загружено на сервер', auto_now_add=True)

    class Meta:
        ordering = ['-measured_at']
        indexes = [models.Index(fields=['vehicle', 'pid', 'measured_at'])]
        # Constraint + bulk_create(ignore_conflicts=True) в API — защита от дублей при retry.
        constraints = [
            models.UniqueConstraint(
                fields=['vehicle', 'pid', 'measured_at'],
                name='unique_reading_per_vehicle_pid_time',
            )
        ]
        verbose_name = 'Показание'
        verbose_name_plural = 'Показания'

    def __str__(self):
        """«Lada Vesta: 0C = 2350.0»."""
        return f'{self.vehicle}: {self.pid} = {self.value}'


class Trip(models.Model):
    """Поездка — агрегат поверх показаний; живёт вечно (Readings храним 90 дней)."""

    vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.CASCADE,
        related_name='trips',
        verbose_name='Автомобиль',
    )
    started_at = models.DateTimeField('Начало')
    # NULL, пока поездка идёт; закрывается по выключению зажигания или таймауту.
    ended_at = models.DateTimeField('Конец', null=True, blank=True)
    # Метрики при открытии нулевые, досчитываются к закрытию.
    distance_km = models.FloatField('Дистанция, км', default=0)
    duration_s = models.PositiveIntegerField('Длительность, с', default=0)
    max_speed = models.FloatField('Макс. скорость', default=0)
    avg_speed = models.FloatField('Ср. скорость', default=0)

    class Meta:
        ordering = ['-started_at']
        indexes = [models.Index(fields=['vehicle', 'started_at'])]
        verbose_name = 'Поездка'
        verbose_name_plural = 'Поездки'

    def __str__(self):
        """«Lada Vesta: 22.11.2026 14:30»."""
        return f'{self.vehicle}: {self.started_at:%d.%m.%Y %H:%M}'
