"""Аутентификация адаптеров: Authorization: Device <device_id>:<secret>."""
from django.utils.crypto import constant_time_compare
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from .models import Adapter


class AdapterAuthentication(BaseAuthentication):
    """Проверяет device_id + secret адаптера из заголовка запроса."""

    def authenticate(self, request):
        auth = request.headers.get('Authorization', '')
        if not auth.startswith('Device '):
            return None  # не наш формат — пропускаем, пусть проверяют другие классы
        try:
            device_id, secret = auth[len('Device '):].split(':', 1)
        except ValueError:
            raise AuthenticationFailed('Неверный формат заголовка')
        try:
            adapter = Adapter.objects.get(device_id=device_id)
        except Adapter.DoesNotExist:
            raise AuthenticationFailed('Неизвестный адаптер')
        # constant_time_compare — защита от атак по времени при сравнении секретов
        if not constant_time_compare(adapter.secret, secret):
            raise AuthenticationFailed('Неверный секрет')
        if not adapter.is_active:
            raise AuthenticationFailed('Адаптер неактивен')
        return (adapter, None)  # request.user теперь — объект Adapter

    def authenticate_header(self, request):
        return 'Device'
