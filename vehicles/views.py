"""API-вью: приём телеметрии от адаптеров."""
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import AdapterAuthentication
from .models import Reading
from .permissions import IsAdapter
from .serializers import TelemetryBatchSerializer
from .trips import process_readings


class TelemetryView(APIView):
    """POST /api/telemetry/ — батч показаний от адаптера.

    `accepted` в ответе — количество ПРИНЯТЫХ к обработке строк, включая те,
    что отброшены как дубли (`ignore_conflicts=True`). Это честная семантика
    «сколько пришло», а не «сколько создано». Точное число созданных в SQLite
    получить дёшево нельзя; для мониторинга хватает разницы с count() в БД.
    """

    authentication_classes = [AdapterAuthentication]
    permission_classes = [IsAdapter]

    def post(self, request):
        serializer = TelemetryBatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        adapter = request.user  # IsAdapter гарантирует: это Adapter, не AnonymousUser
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
        # ignore_conflicts + constraint из модели: дубли от retry отбрасываются в БД
        Reading.objects.bulk_create(objs, batch_size=1000, ignore_conflicts=True)

        # Пересобираем поездки машины по накопленным показаниям скорости.
        # Функция идемпотентна: повторный вызов не создаёт дублей.
        process_readings(vehicle)

        return Response({'accepted': len(objs)}, status=status.HTTP_201_CREATED)