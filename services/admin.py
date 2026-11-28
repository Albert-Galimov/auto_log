"""Админка автосервисов."""
from django.contrib import admin
from django.utils.html import format_html

from .models import ServiceCenter


@admin.register(ServiceCenter)
class ServiceCenterAdmin(admin.ModelAdmin):
    """Реферальный код генерируется сам; подписку можно продлить из списка."""

    list_display = (
        'name', 'referral_code', 'phone',
        'subscription_until', 'active_badge',
    )
    readonly_fields = ('referral_code',)
    search_fields = ('name', 'referral_code')
    actions = ('extend_subscription_30d',)

    @admin.display(description='Подписка')
    def active_badge(self, obj):
        """Цветной бейдж «активна / нет» — для быстрого взгляда на список."""
        if obj.has_active_subscription:
            return format_html(
                '<span style="color: green; font-weight: bold;">активна</span>'
            )
        return format_html(
            '<span style="color: red; font-weight: bold;">нет</span>'
        )

    @admin.action(description='Продлить подписку на 30 дней')
    def extend_subscription_30d(self, request, queryset):
        """Массовое действие: продлить выбранным сервисам подписку."""
        for service in queryset:
            service.activate_subscription(days=30)
        self.message_user(request, f'Подписка продлена: {queryset.count()} сервисов')