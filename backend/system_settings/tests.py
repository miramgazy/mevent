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

    @patch('system_settings.waba_templates.MetaWabaClient.send_template_message')
    def test_waba_template_mappings_test_send_booking_and_password_reset(self, mock_send):
        from decimal import Decimal
        from django.test import override_settings
        from accounts.models import BanquetBooking, Cafe

        mock_send.return_value = {'messages': [{'id': 'wamid.test123'}]}

        self.client.force_authenticate(user=self.superadmin)
        booking_mappings = {
            'header': [{'index': 1, 'source': 'client_name', 'fallback': 'Гость'}],
            'body': [
                {'index': 1, 'source': 'cafe_name', 'fallback': '—'},
                {'index': 2, 'source': 'event_name', 'fallback': 'Банкет'},
                {'index': 3, 'source': 'date', 'fallback': '—'},
                {'index': 4, 'source': 'time', 'fallback': '—'},
                {'index': 5, 'source': 'number_of_people', 'fallback': '1'},
                {'index': 6, 'source': 'prepayment', 'fallback': '0'},
                {'index': 7, 'source': 'confirmation_code', 'fallback': '0000'},
                {'index': 8, 'source': 'cafe_instagram', 'fallback': 'не указан'},
            ],
            'buttons': [],
        }
        reset_mappings = {
            'header': [],
            'body': [{'index': 1, 'source': 'confirmation_code', 'fallback': '000000'}],
            'buttons': [{'index': 0, 'sub_type': 'url', 'param_index': 1, 'source': 'confirmation_code', 'fallback': '000000'}],
        }

        res_save = self.client.put(
            '/api/settings/',
            {
                'waba_enabled': True,
                'waba_access_token': 'EAAG_TEST_SEND_TOKEN_111',
                'waba_account_id': '109283746501928',
                'waba_selected_phone_id': '525197927353331',
                'waba_selected_template_name': 'mevent_note_version2',
                'waba_selected_template_language': 'kk',
                'waba_template_mappings': booking_mappings,
                'waba_reset_template_name': 'verification_code',
                'waba_reset_template_language': 'ru',
                'waba_reset_template_mappings': reset_mappings,
            },
            format='json',
        )
        self.assertEqual(res_save.status_code, status.HTTP_200_OK)
        self.assertTrue(len(res_save.data['booking_placeholders']) > 10)
        self.assertTrue(len(res_save.data['password_reset_placeholders']) >= 5)

        # 1) Тестовая отправка шаблона сброса пароля (проверяем body + url button)
        res_test = self.client.post(
            '/api/settings/waba/test/',
            {'slot': 'password_reset', 'test_phone': '87081234567'},
            format='json',
        )
        self.assertEqual(res_test.status_code, status.HTTP_200_OK)
        call_kwargs = mock_send.call_args.kwargs
        self.assertEqual(call_kwargs['to_phone'], '77081234567')
        self.assertEqual(call_kwargs['template_name'], 'verification_code')
        self.assertEqual(call_kwargs['language_code'], 'ru')
        self.assertEqual(call_kwargs['components'][0]['type'], 'body')
        self.assertEqual(call_kwargs['components'][1]['type'], 'button')
        self.assertEqual(call_kwargs['components'][1]['sub_type'], 'url')

        # 2) Отправка кода подтверждения банкета через WhatsApp (Meta WABA)
        cafe = Cafe.objects.create(name='Элегант', address='ул. Абая 1', phone_number='+77001112233', instagram_account='')
        booking = BanquetBooking.objects.create(
            cafe=cafe,
            client_name='Алибек',
            client_phone='+77089998877',
            event_name='Юбилей',
            date='2026-12-25',
            time='18:30:00',
            duration_hours=4,
            number_of_people=80,
            price_per_visitor=Decimal('10000.00'),
            prepayment=Decimal('200000.00'),
        )
        mock_send.reset_mock()
        with override_settings(CELERY_TASK_ALWAYS_EAGER=True):
            res_code = self.client.post(
                f'/api/bookings/{booking.id}/send-code/',
                {'method': 'whatsapp'},
                format='json',
            )
        self.assertEqual(res_code.status_code, status.HTTP_200_OK)
        mock_send.assert_called_once()
        b_kwargs = mock_send.call_args.kwargs
        self.assertEqual(b_kwargs['to_phone'], '77089998877')
        self.assertEqual(b_kwargs['template_name'], 'mevent_note_version2')
        header_params = b_kwargs['components'][0]['parameters']
        body_params = b_kwargs['components'][1]['parameters']
        self.assertEqual(header_params[0]['text'], 'Алибек')
        self.assertEqual(body_params[0]['text'], 'Элегант')
        self.assertEqual(body_params[2]['text'], '25.12.2026')
        self.assertEqual(body_params[3]['text'], '18:30')
        # Пустой instagram заменился fallback-значением
        self.assertEqual(body_params[7]['text'], 'не указан')

        # 3) Запрос сброса пароля отправляет 6-значный код в WhatsApp через шаблон verification_code
        self.admin.phone_number = '+77075554433'
        self.admin.save(update_fields=['phone_number'])
        mock_send.reset_mock()
        self.client.force_authenticate(user=None)
        with override_settings(CELERY_TASK_ALWAYS_EAGER=True):
            res_reset = self.client.post(
                '/api/password-reset/request/',
                {'phone_number': '+77075554433'},
                format='json',
            )
        self.assertEqual(res_reset.status_code, status.HTTP_200_OK)
        self.assertIn('WhatsApp', res_reset.data['message'])
        mock_send.assert_called_once()
        r_kwargs = mock_send.call_args.kwargs
        self.assertEqual(r_kwargs['to_phone'], '77075554433')
        self.assertEqual(r_kwargs['template_name'], 'verification_code')
        self.assertEqual(r_kwargs['components'][1]['sub_type'], 'url')
