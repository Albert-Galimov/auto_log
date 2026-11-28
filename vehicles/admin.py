"""Админка автомобилей, адаптеров, телеметрии и поездок."""
from django.contrib import admin
from .models import Vehicle, Adapter, Reading, Trip


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    """Список машин: марка/модель, год, владелец; поиск по VIN и владельцу."""

    list_display = ('id','make', 'model', 'year', 'owner', 'created_at')
    list_filter = ('make',)
    search_fields = ('make', 'model', 'vin', 'owner__username')


@admin.register(Adapter)
class AdapterAdmin(admin.ModelAdmin):
    """Адаптеры: тип, привязанный автомобиль и статус активности."""

    list_display = ('device_id', 'kind', 'vehicle', 'is_active', 'firmware')
    list_filter = ('is_active', 'kind')
    search_fields = ('device_id',)
    fields = ('device_id', 'secret', 'firmware', 'vehicle', 'is_active', 'kind')


@admin.register(Reading)
class ReadingAdmin(admin.ModelAdmin):
    """Телеметрия: фильтр по PID и машине, свежие записи сверху."""

    list_display = ('vehicle', 'pid', 'value', 'measured_at', 'uploaded_at')
    list_filter = ('pid', 'vehicle')


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    """Поездки: начало/конец и метрики в списке, фильтр по машине."""

    list_display = ('id', 'vehicle', 'started_at', 'ended_at', 'distance_km', 'max_speed')
    list_filter = ('vehicle',)
