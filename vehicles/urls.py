"""Маршруты API автомобилей, телеметрии, адаптеров."""
from django.urls import path

from .views import BindAdapterView, MyAdaptersView, MyVehiclesView, TelemetryView

urlpatterns = [
    path('telemetry/', TelemetryView.as_view(), name='api-telemetry'),
    path('vehicles/', MyVehiclesView.as_view(), name='my-vehicles'),
    path('vehicles/adapters/', MyAdaptersView.as_view(), name='my-adapters'),
    path('vehicles/adapters/bind/', BindAdapterView.as_view(), name='bind-adapter'),
]