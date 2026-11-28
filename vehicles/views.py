"""API-вью: приём телеметрии от адаптеров."""
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import AdapterAuthentication
from .models import Reading
from .permissions import IsAdapter
from .serializers import TelemetryBatchSerializer


class TelemetryView(APIView):
    """POST /api/telemetry/ — батч показаний от адаптера."""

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
        return Response({'accepted': len(objs)}, status=status.HTTP_201_CREATED)
