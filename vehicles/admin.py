"""Админка автомобилей, адаптеров, телеметрии и поездок."""
from django.contrib import admin
from .models import Vehicle, Adapter, Reading, Trip


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    """Список машин: марка/модель, владелец, сервис; поиск по VIN."""

    list_display = ('make', 'model', 'year', 'owner', 'service', 'created_at')
    list_filter = ('make',)
    search_fields = ('make', 'model', 'vin')


@admin.register(Adapter)
class AdapterAdmin(admin.ModelAdmin):
    """Адаптеры: виден привязанный автомобиль и статус активности."""

    list_display = ('device_id', 'vehicle', 'is_active', 'firmware')
    list_filter = ('is_active',)
    search_fields = ('device_id',)


@admin.register(Reading)
class ReadingAdmin(admin.ModelAdmin):
    """Телеметрия: фильтр по PID и машине, свежие записи сверху."""

    list_display = ('vehicle', 'pid', 'value', 'measured_at', 'uploaded_at')
    list_filter = ('pid', 'vehicle')


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    """Поездки: начало/конец и метрики в списке, фильтр по машине."""

    list_display = ('vehicle', 'started_at', 'ended_at', 'distance_km', 'max_speed')
    list_filter = ('vehicle',)
