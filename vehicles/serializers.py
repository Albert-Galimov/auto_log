"""Сериализаторы: телеметрия от адаптера + API клиента (машины, адаптеры)."""
from django.utils.crypto import constant_time_compare
from rest_framework import serializers

from .models import Adapter, Vehicle


class ReadingItemSerializer(serializers.Serializer):
    """Одно показание внутри батча (ключи строго pid/value/measured_at)."""

    pid = serializers.CharField(max_length=8)
    value = serializers.FloatField()
    measured_at = serializers.DateTimeField()


class TelemetryBatchSerializer(serializers.Serializer):
    """Батч показаний: адаптер шлёт список за один запрос."""

    readings = ReadingItemSerializer(many=True)


class AdapterShortSerializer(serializers.ModelSerializer):
    """Краткая инфа об адаптере для вложения в Vehicle."""

    class Meta:
        model = Adapter
        fields = ('id', 'device_id', 'firmware', 'kind', 'is_active')


class VehicleSerializer(serializers.ModelSerializer):
    """Машина клиента + вложенный адаптер. Поддерживает создание (POST)."""
    adapter = AdapterShortSerializer(read_only=True)

    class Meta:
        model = Vehicle
        fields = ('id', 'vin', 'make', 'model', 'year', 'created_at', 'adapter')
        read_only_fields = ('id', 'created_at', 'adapter')


class AdapterSerializer(serializers.ModelSerializer):
    """Адаптер клиента + вложенная машина (если привязан)."""

    vehicle = VehicleSerializer(read_only=True)

    class Meta:
        model = Adapter
        fields = ('id', 'device_id', 'firmware', 'kind', 'is_active', 'vehicle')


class BindAdapterSerializer(serializers.Serializer):
    """Привязка адаптера к машине: device_id + secret + vehicle_id.

    Порядок проверок:
    1. машина существует и принадлежит пользователю;
    2. у машины ещё нет адаптера (OneToOne — иначе IntegrityError → 500);
    3. адаптер существует, активен, свободен;
    4. секрет совпадает (constant_time_compare).

    Секрет проверяется последним, чтобы не раскрывать существование
    адаптера по device_id без знания секрета.
    """

    device_id = serializers.CharField(max_length=32)
    secret = serializers.CharField(max_length=64)
    vehicle_id = serializers.IntegerField()

    def validate(self, attrs):
        request = self.context['request']

        try:
            vehicle = Vehicle.objects.get(pk=attrs['vehicle_id'], owner=request.user)
        except Vehicle.DoesNotExist:
            raise serializers.ValidationError(
                {'vehicle_id': 'Машина не найдена или не ваша'},
            )

        # Adapter.vehicle — OneToOne: у машины не может быть двух адаптеров.
        # Без этой проверки вторая привязка упадёт с IntegrityError → 500.
        if hasattr(vehicle, 'adapter') and vehicle.adapter is not None:
            raise serializers.ValidationError(
                {'vehicle_id': 'У машины уже есть адаптер'},
            )

        try:
            adapter = Adapter.objects.get(device_id=attrs['device_id'])
        except Adapter.DoesNotExist:
            raise serializers.ValidationError(
                {'device_id': 'Адаптер с таким ID не найден'},
            )

        if not adapter.is_active:
            raise serializers.ValidationError(
                {'device_id': 'Адаптер деактивирован'},
            )

        if not constant_time_compare(adapter.secret, attrs['secret']):
            raise serializers.ValidationError(
                {'secret': 'Неверный секрет адаптера'},
            )

        if adapter.vehicle is not None:
            raise serializers.ValidationError(
                {'device_id': 'Адаптер уже привязан к другой машине'},
            )

        attrs['adapter'] = adapter
        attrs['vehicle'] = vehicle
        return attrs

    def create(self, validated_data):
        adapter = validated_data['adapter']
        vehicle = validated_data['vehicle']
        adapter.vehicle = vehicle
        adapter.save(update_fields=['vehicle'])
        return adapter