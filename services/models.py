import secrets

from django.db import models


def _generate_referral_code():
    """Генерирует 6-символьный код без похожих пар (0/O, 1/I)."""
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    return ''.join(secrets.choice(alphabet) for _ in range(6))


class ServiceCenter(models.Model):
    """Автосервис. Видит данные клиентов, привязавшихся по реферальному коду."""

    name = models.CharField('Название', max_length=200)
    address = models.CharField('Адрес', max_length=300, blank=True)
    phone = models.CharField('Телефон', max_length=20, blank=True)

    referral_code = models.CharField(
        'Реферальный код', max_length=6, unique=True, blank=True,
    )

    class Meta:
        verbose_name = 'Автосервис'
        verbose_name_plural = 'Автосервисы'

    def save(self, *args, **kwargs):
        """При первом сохранении генерирует реферальный код."""
        if not self.referral_code:
            for _ in range(10):  # страховка от коллизии
                candidate = _generate_referral_code()
                if not ServiceCenter.objects.filter(referral_code=candidate).exists():
                    self.referral_code = candidate
                    break
            else:
                raise ValueError('Не удалось сгенерировать уникальный реферальный код')
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
