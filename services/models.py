"""Модели автосервисов."""
import secrets
from datetime import date, timedelta

from django.db import models


def _generate_referral_code():
    """Генерирует 6-символьный код без похожих пар (0/O, 1/I)."""
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    return ''.join(secrets.choice(alphabet) for _ in range(6))


class ServiceCenter(models.Model):
    """Автосервис. Видит данные клиентов, привязавшихся по реферальному коду.

    Доступ к кабинету — по оплаченной подписке (3000 ₽/мес, 30 дней от даты
    оплаты). Без подписки кабинет закрыт целиком (гейт C). Когда появятся
    алерты, светофор и AI-сводка — ослабим до гейта A: кабинет открыт,
    скрыты только эти блоки, логи машин видны.
    """

    name = models.CharField('Название', max_length=200)
    address = models.CharField('Адрес', max_length=300, blank=True)
    phone = models.CharField('Телефон', max_length=20, blank=True)
    referral_code = models.CharField(
        'Реферальный код', max_length=6, unique=True, blank=True,
    )
    subscription_until = models.DateField(
        'Подписка оплачена до', null=True, blank=True,
    )

    class Meta:
        verbose_name = 'Автосервис'
        verbose_name_plural = 'Автосервисы'

    @property
    def has_active_subscription(self):
        """Доступ к кабинету: оплачено до сегодняшнего дня включительно."""
        return (
            self.subscription_until is not None
            and self.subscription_until >= date.today()
        )

    def activate_subscription(self, days=30):
        """Продлевает подписку на days дней от сегодняшнего дня.

        Не от текущего значения subscription_until — если сервис оплатил
        с опозданием, новый срок отсчитывается от даты оплаты, а не от
        «просроченной» даты. Прошлые дни не сгорают, но и не накапливаются.
        """
        self.subscription_until = date.today() + timedelta(days=days)
        self.save(update_fields=['subscription_until'])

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