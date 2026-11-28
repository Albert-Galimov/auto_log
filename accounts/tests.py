"""Тесты регистрации, профиля и сквозной JWT-аутентификации."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APITestCase

from services.models import ServiceCenter

User = get_user_model()


class RegisterAPITest(APITestCase):
    """POST /api/auth/register/ — сценарии с рефкодом и без."""

    def setUp(self):
        self.service = ServiceCenter.objects.create(name='Автосервис брата')

    def test_register_without_referral(self):
        resp = self.client.post('/api/auth/register/', {
            'username': 'newuser', 'password': 'strongPass123',
        })
        self.assertEqual(resp.status_code, 201)
        self.assertIn('access', resp.data)
        self.assertIn('refresh', resp.data)
        self.assertIn('user', resp.data)

        user = User.objects.get(username='newuser')
        self.assertIsNone(user.service)
        self.assertEqual(user.role, 'client')
        self.assertFalse(user.has_active_subscription)

    def test_register_with_valid_referral(self):
        resp = self.client.post('/api/auth/register/', {
            'username': 'newuser', 'password': 'strongPass123',
            'referral_code': self.service.referral_code,
        })
        self.assertEqual(resp.status_code, 201)
        user = User.objects.get(username='newuser')
        self.assertEqual(user.service, self.service)

    def test_register_with_invalid_referral(self):
        resp = self.client.post('/api/auth/register/', {
            'username': 'newuser', 'password': 'strongPass123',
            'referral_code': 'ZZZZZZ',
        })
        self.assertEqual(resp.status_code, 400)
        self.assertIn('referral_code', resp.data)
        self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_register_weak_password(self):
        resp = self.client.post('/api/auth/register/', {
            'username': 'newuser', 'password': '123',
        })
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(User.objects.filter(username='newuser').exists())


class MeAPITest(APITestCase):
    """GET /api/auth/me/ — только авторизованным."""

    def test_requires_auth(self):
        resp = self.client.get('/api/auth/me/')
        self.assertEqual(resp.status_code, 401)

    def test_returns_profile(self):
        user = User.objects.create_user(username='u1', password='pass12345')
        self.client.force_authenticate(user=user)
        resp = self.client.get('/api/auth/me/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['username'], 'u1')
        self.assertEqual(resp.data['role'], 'client')
        self.assertFalse(resp.data['has_active_subscription'])


class JWTAuthEndToEndTest(APITestCase):
    """Сквозной тест: реальный JWT через заголовок Bearer, без force_authenticate.

    force_authenticate обходит authentication_classes, поэтому не проверяет,
    что JWT настроен в settings. Этот тест закрывает дыру: если
    REST_FRAMEWORK['DEFAULT_AUTHENTICATION_CLASSES'] не содержит
    JWTAuthentication (или rest_framework_simplejwt не в INSTALLED_APPS) —
    тест упадёт с 401, хотя все остальные тесты будут зелёными.
    """

    def setUp(self):
        self.user = User.objects.create_user(
            username='jwt_user', password='strongPass123',
        )

    def test_login_then_me_with_bearer(self):
        # 1. Логин — получаем access
        resp = self.client.post('/api/auth/login/', {
            'username': 'jwt_user', 'password': 'strongPass123',
        })
        self.assertEqual(resp.status_code, 200)
        access = resp.data['access']
        self.assertTrue(access)

        # 2. Запрос с Bearer (никакого force_authenticate)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        resp = self.client.get('/api/auth/me/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['username'], 'jwt_user')
        self.assertEqual(resp.data['role'], 'client')

    def test_me_without_token_returns_401(self):
        """Без Bearer /me/ должен отдавать 401 (индикатор WWW-Authenticate от JWT)."""
        resp = self.client.get('/api/auth/me/')
        self.assertEqual(resp.status_code, 401)

    def test_login_wrong_password(self):
        resp = self.client.post('/api/auth/login/', {
            'username': 'jwt_user', 'password': 'wrong',
        })
        self.assertEqual(resp.status_code, 401)