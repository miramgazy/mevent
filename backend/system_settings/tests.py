from unittest.mock import patch
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from system_settings.models import SystemSettings


class SystemSettingsTests(APITestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username='superadmin',
            email='super@mevent.kz',
            password='Password123',
            role='admin',
        )
        self.admin = User.objects.create_user(
            username='cafe_admin',
            email='admin@mevent.kz',
            password='Password123',
            role='admin',
            is_staff=True,
        )

    def test_only_superadmin_can_access_settings(self):
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.client.get('/api/settings/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post('/api/settings/waba/sync/', {}, format='json').status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/settings/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['has_waba_access_token'])
        self.assertFalse(res.data['has_email_host_password'])

    def test_secrets_are_encrypted_in_database_and_never_returned_in_plaintext(self):
        self.client.force_authenticate(user=self.superadmin)
        secret_waba = 'EAAG_SUPER_SECRET_PERMANENT_TOKEN_123456789'
        secret_smtp = 'super-secret-smtp-app-password'

        res = self.client.put(
            '/api/settings/',
            {
                'waba_enabled': True,
                'waba_access_token': secret_waba,
                'waba_account_id': '109283746501928',
                'email_enabled': True,
                'email_host': 'smtp.gmail.com',
                'email_port': 587,
                'email_use_tls': True,
                'email_use_ssl': False,
                'email_host_user': 'noreply@mevent.kz',
                'email_host_password': secret_smtp,
                'default_from_email': 'noreply@mevent.kz',
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data['has_waba_access_token'])
        self.assertTrue(res.data['has_email_host_password'])
        self.assertNotIn(secret_waba, str(res.data))
        self.assertNotIn(secret_smtp, str(res.data))

        cfg = SystemSettings.get_solo()
        self.assertNotEqual(cfg.waba_access_token_encrypted, secret_waba)
        self.assertNotEqual(cfg.email_host_password_encrypted, secret_smtp)
        self.assertEqual(cfg.get_waba_access_token(), secret_waba)
        self.assertEqual(cfg.get_email_host_password(), secret_smtp)

        # Обновление без повторного ввода секретов не затирает их
        res2 = self.client.put('/api/settings/', {'waba_api_version': 'v22.0', 'waba_access_token': ''}, format='json')
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        cfg.refresh_from_db()
        self.assertEqual(cfg.get_waba_access_token(), secret_waba)

    @patch('system_settings.views.MetaWabaClient.fetch_message_templates')
    @patch('system_settings.views.MetaWabaClient.fetch_phone_numbers')
    def test_waba_sync_fetches_and_caches_phones_and_templates(self, mock_phones, mock_templates):
        mock_phones.return_value = [
            {
                'id': '555000111222',
                'display_phone_number': '+7 708 123 45 67',
                'verified_name': 'mEvent Hall',
                'quality_rating': 'GREEN',
                'status': 'CONNECTED',
                'code_verification_status': 'VERIFIED',
            }
        ]
        mock_templates.return_value = [
            {
                'id': 'tpl-1',
                'name': 'booking_confirm_ru',
                'status': 'APPROVED',
                'category': 'UTILITY',
                'language': 'ru',
                'header_text': 'Подтверждение брони',
                'body_text': 'Ваш код подтверждения: {{1}}',
                'components': [],
            }
        ]

        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(
            '/api/settings/waba/sync/',
            {
                'waba_access_token': 'EAAG_TEST_TOKEN_999999',
                'waba_account_id': '109283746501928',
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data['phones']), 1)
        self.assertEqual(len(res.data['templates']), 1)

        cfg = SystemSettings.get_solo()
        self.assertEqual(cfg.waba_selected_phone_id, '555000111222')
        self.assertEqual(len(cfg.waba_phones_cache), 1)
        self.assertEqual(len(cfg.waba_templates_cache), 1)
        self.assertEqual(cfg.get_waba_access_token(), 'EAAG_TEST_TOKEN_999999')

    def test_tls_and_ssl_cannot_both_be_enabled(self):
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.put(
            '/api/settings/',
            {'email_use_tls': True, 'email_use_ssl': True},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
