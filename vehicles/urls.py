"""Маршруты API автомобилей и телеметрии."""
from django.urls import path

from .views import TelemetryView

urlpatterns = [
    path('api/telemetry/', TelemetryView.as_view(), name='api-telemetry'),
]
