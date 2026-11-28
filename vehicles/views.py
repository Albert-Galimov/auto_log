"""API-вью: телеметрия от адаптеров + клиентские эндпоинты (машины, адаптеры)."""
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import AdapterAuthentication
from .models import Adapter, Reading, Vehicle
from .permissions import IsAdapter
from .serializers import (
    AdapterSerializer,
    BindAdapterSerializer,
    TelemetryBatchSerializer,
    VehicleSerializer,
)
from .trips import process_readings


class TelemetryView(APIView):
    """POST /api/telemetry/ — батч показаний от адаптера.

    `accepted` — количество ПРИНЯТЫХ к обработке строк, включая дубли
    (ignore_conflicts=True). Это честная семантика «сколько пришло».
    """

    authentication_classes = [AdapterAuthentication]
    permission_classes = [IsAdapter]

    def post(self, request):
        serializer = TelemetryBatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        adapter = request.user
        if adapter.vehicle is None:
            return Response(
                {'detail': 'Адаптер не привязан к машине'},
                status=status.HTTP_409_CONFLICT,
            )

        vehicle = adapter.vehicle
        objs = [
            Reading(vehicle=vehicle, **item)
            for item in serializer.validated_data['readings']
        ]
        Reading.objects.bulk_create(objs, batch_size=1000, ignore_conflicts=True)
        process_readings(vehicle)

        return Response({'accepted': len(objs)}, status=status.HTTP_201_CREATED)


class MyVehiclesView(generics.ListCreateAPIView):
    """GET /api/vehicles/ — список, POST /api/vehicles/ — создание машины."""

    serializer_class = VehicleSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return (
            Vehicle.objects
            .filter(owner=self.request.user)
            .select_related('adapter')
            .order_by('-created_at')
        )

    def perform_create(self, serializer):
        # Автоматически назначаем владельцем текущего пользователя
        serializer.save(owner=self.request.user)


class MyAdaptersView(generics.ListAPIView):
    """GET /api/vehicles/adapters/ — адаптеры, привязанные к машинам пользователя."""

    serializer_class = AdapterSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return (
            Adapter.objects
            .filter(vehicle__owner=self.request.user)
            .select_related('vehicle')
        )


class BindAdapterView(generics.CreateAPIView):
    """POST /api/vehicles/adapters/bind/ — привязать адаптер к машине."""

    serializer_class = BindAdapterSerializer
    permission_classes = [permissions.IsAuthenticated]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        adapter = serializer.save()
        return Response(
            AdapterSerializer(adapter).data,
            status=status.HTTP_201_CREATED,
        )