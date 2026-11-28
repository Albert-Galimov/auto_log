"""Сериализаторы аккаунтов: регистрация с рефкодом, профиль, JWT с ролью."""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import (
    TokenObtainPairSerializer as BaseTokenObtainPairSerializer,
)

from services.models import ServiceCenter

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    """Регистрация клиента. Рефкод опционален: с ним — привязка к сервису."""

    password = serializers.CharField(write_only=True, min_length=8)
    referral_code = serializers.CharField(
        write_only=True, required=False, allow_blank=True,
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'password', 'referral_code')
        extra_kwargs = {
            'email': {'required': False, 'allow_blank': True},
        }

    def validate_password(self, value):
        """Прогоняет пароль через AUTH_PASSWORD_VALIDATORS из settings."""
        validate_password(value)
        return value

    def validate_referral_code(self, value):
        """Если код передан — он должен существовать."""
        if not value:
            return value
        if not ServiceCenter.objects.filter(referral_code=value).exists():
            raise serializers.ValidationError('Неверный реферальный код')
        return value

    def create(self, validated_data):
        referral_code = validated_data.pop('referral_code', '')
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        if referral_code:
            user.service = ServiceCenter.objects.get(referral_code=referral_code)
        user.save()
        return user


class ServiceShortSerializer(serializers.Serializer):
    """Краткая инфа о сервисе для профиля (id + имя + рефкод для шаринга)."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    referral_code = serializers.CharField()


class UserSerializer(serializers.ModelSerializer):
    """Профиль пользователя: роль, сервис, статус подписки."""

    service = ServiceShortSerializer(read_only=True)
    has_active_subscription = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = (
            'id', 'username', 'email', 'role', 'service',
            'subscription_until', 'has_active_subscription',
        )


class CustomTokenObtainPairSerializer(BaseTokenObtainPairSerializer):
    """JWT-логин: кладём role/username в токен и user-объект в ответ."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['role'] = user.role
        token['username'] = user.username
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data['user'] = UserSerializer(self.user).data
        return data