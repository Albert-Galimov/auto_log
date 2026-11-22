"""Автосервисы — бизнес-партнёры платформы."""
from django.db import models


class ServiceCenter(models.Model):
    """Автосервис, подключённый к платформе: «визитка» для приложения клиента."""

    name = models.CharField('Название', max_length=100)
    address = models.CharField('Адрес', max_length=200, blank=True)
    phone = models.CharField('Телефон', max_length=20, blank=True)

    class Meta:
        verbose_name = 'Автосервис'
        verbose_name_plural = 'Автосервисы'

    def __str__(self):
        """Название сервиса."""
        return self.name
