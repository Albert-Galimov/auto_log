"""Админка автосервисов."""
from django.contrib import admin
from .models import ServiceCenter


@admin.register(ServiceCenter)
class ServiceCenterAdmin(admin.ModelAdmin):
    """Список сервисов с поиском по названию."""

    list_display = ('name', 'phone', 'address')
    search_fields = ('name',)
