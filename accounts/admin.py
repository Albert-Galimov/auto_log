"""Админка пользователей: роли и сервис прямо в карточке пользователя."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group

from .models import User


admin.site.unregister(Group)


@admin.register(User)
class AutoLogUserAdmin(UserAdmin):
    """Стандартная админка User + наши поля role и service."""

    list_display = ('username', 'email', 'role', 'service', 'is_staff')
    list_filter = ('role', 'is_staff')
    fieldsets = UserAdmin.fieldsets + (
        ('AutoLog', {'fields': ('role', 'service')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('AutoLog', {'fields': ('role', 'service')}),
    )
