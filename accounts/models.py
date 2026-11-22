from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Пользователь приложения: автовладелец или сотрудник сервиса."""

    ROLE_CHOICES = (
        ('client', 'Владелец авто'),
        ('service', 'Сотрудник сервиса'),
    )
    role = models.CharField('Роль', max_length=10, choices=ROLE_CHOICES, default='client')
    service = models.ForeignKey(
        'services.ServiceCenter',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='staff',
        verbose_name='Автосервис',
    )

    def __str__(self):
        return f'{self.username} ({self.get_role_display()})'
