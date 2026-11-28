"""Права доступа для API."""
from rest_framework.permissions import BasePermission

from .models import Adapter


class IsAdapter(BasePermission):
    """Пропускает только запросы, аутентифицированные как адаптер."""

    def has_permission(self, request, view):
        return isinstance(request.user, Adapter)
