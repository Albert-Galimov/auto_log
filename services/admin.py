"""Админка автосервисов."""
from django.contrib import admin

from .models import ServiceCenter


@admin.register(ServiceCenter)
class ServiceCenterAdmin(admin.ModelAdmin):
    """Реферальный код генерируется сам и не редактируется вручную."""

    list_display = ('name', 'referral_code', 'phone')
    readonly_fields = ('referral_code',)
