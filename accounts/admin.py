"""Админка пользователей: роли, сервис и подписка прямо в карточке."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group

from .models import User


admin.site.unregister(Group)


@admin.register(User)
class AutoLogUserAdmin(UserAdmin):
    """Стандартная админка User + наши поля role, service и подписка."""

    list_display = ('username', 'email', 'role', 'service', 'subscription_until', 'is_staff')
    list_filter = ('role', 'is_staff')
    fieldsets = UserAdmin.fieldsets + (
        ('AutoLog', {'fields': ('role', 'service', 'subscription_until')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('AutoLog', {'fields': ('role', 'service', 'subscription_until')}),
    )
