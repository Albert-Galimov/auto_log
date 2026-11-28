"""Сериализаторы: проверка данных, приходящих по API."""
from rest_framework import serializers


class ReadingItemSerializer(serializers.Serializer):
    """Одно показание внутри батча."""

    pid = serializers.CharField(max_length=8)
    value = serializers.FloatField()
    measured_at = serializers.DateTimeField()  # ISO-формат: 2026-11-22T20:30:00Z


class TelemetryBatchSerializer(serializers.Serializer):
    """Батч показаний: адаптер шлёт список за один запрос."""

    readings = ReadingItemSerializer(many=True)
