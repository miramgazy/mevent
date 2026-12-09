from decimal import Decimal
from unittest.mock import patch
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import BanquetBooking, BookingItem, Cafe, PrepaymentHistory, User
from iiko_integration.models import IikoNomenclatureItem, IikoOrganizationConfig, IikoWebhookEvent


def _sample_banquet_webhook(reserve_id='res-banquet-1', is_deleted=False, prepay_sum=8750.0, status_name='Confirmed'):
    return [
        {
            'eventType': 'ReserveUpdate',
            'eventTime': '2026-06-06 14:30:00.123',
            'organizationId': '7bc05553-4b68-44e8-b7bc-37be63c6d9e9',
            'correlationId': 'corr-123',
            'eventInfo': {
                'id': reserve_id,
                'organizationId': '7bc05553-4b68-44e8-b7bc-37be63c6d9e9',
                'creationStatus': 'Success',
                'isDeleted': is_deleted,
                'reserve': {
                    'id': reserve_id,
                    'estimatedStartTime': '2026-06-20 19:00:00.000',
                    'durationInMinutes': 180,
                    'guestsCount': 12,
                    'comment': 'Юбилей у окна',
                    'status': status_name,
                    'tableIds': ['table-1'],
                    'phone': '+77081234567',
                    'eventType': 'Юбилей',
                    'customer': {
                        'id': 'cust-1',
                        'name': 'Алибек',
                        'surname': 'Нурланов',
                        'email': 'alibek@example.com',
                        'comment': 'VIP гость',
                    },
                    'order': {
                        'id': 'ord-1',
                        'sum': 25000.0,
                        'items': [
                            {
                                'id': 'item-1',
                                'productId': 'prod-beshbarmak',
                                'price': 10000.0,
                                'sum': 20000.0,
                                'amount': 2.0,
                                'status': 'Added',
                                'comment': 'Подать к 19:30',
                                'modifiers': [],
                            },
                            {
                                'id': 'item-2',
                                'product': {'id': 'prod-salad', 'name': 'Салат Цезарь'},
                                'price': 2500.0,
                                'sum': 5000.0,
                                'amount': 2.0,
                                'status': 'Added',
                                'modifiers': [],
                            },
                        ],
                        'payments': [
                            {
                                'id': 'pay-1',
                                'paymentTypeKind': 'Card',
                                'sum': prepay_sum,
                                'isPrepay': True,
                            }
                        ],
                        'discounts': [],
                        'orderType': {'id': 'ot-1', 'name': 'Банкет'},
                    },
                },
            },
        }
    ]


def _sample_plain_reserve_webhook(reserve_id='res-table-only-1'):
    return {
        'eventType': 'ReserveUpdate',
        'organizationId': '7bc05553-4b68-44e8-b7bc-37be63c6d9e9',
        'eventInfo': {
            'id': reserve_id,
            'isDeleted': False,
            'reserve': {
                'id': reserve_id,
                'estimatedStartTime': '2026-06-21 18:00:00.000',
                'durationInMinutes': 90,
                'guestsCount': 2,
                'status': 'New',
                'phone': '+77071112233',
                'customer': {'name': 'Динара'},
            },
        },
    }


@override_settings(CELERY_TASK_ALWAYS_EAGER=True)
class IikoIntegrationModuleTests(APITestCase):
    def setUp(self):
        self.cafe = Cafe.objects.create(name='Астана Холл', address='ул. Абая 10', phone_number='+77001112233')
        self.other_cafe = Cafe.objects.create(name='Алматы Зал', address='пр. Достык 5', phone_number='+77009998877')

        self.superadmin = User.objects.create_superuser(
            username='superadmin',
            email='super@mevent.kz',
            password='Password123',
            role='admin',
        )
        self.manager = User.objects.create_user(
            username='manager1',
            email='manager1@mevent.kz',
            password='Password123',
            role='admin',
            is_staff=True,
            cafe=self.cafe,
        )
        self.other_manager = User.objects.create_user(
            username='manager2',
            email='manager2@mevent.kz',
            password='Password123',
            role='admin',
            is_staff=True,
            cafe=self.other_cafe,
        )
        self.assistant = User.objects.create_user(
            username='assistant1',
            email='assistant1@mevent.kz',
            password='Password123',
            role='assistant',
            cafe=self.cafe,
        )

        self.config = IikoOrganizationConfig.objects.create(
            cafe=self.cafe,
            is_enabled=True,
            api_login='test-api-login-secret-1234',
            iiko_organization_id='7bc05553-4b68-44e8-b7bc-37be63c6d9e9',
            import_mode='banquets_only',
            import_dishes=True,
            import_prepayments=True,
            allow_edit_imported=False,
            restaurant_sections_cache=[
                {
                    'id': 'sec-banquet',
                    'name': 'Банкетный зал',
                    'tables': [{'id': 'table-1', 'number': 1, 'name': 'Стол 1'}],
                }
            ],
        )

        IikoNomenclatureItem.objects.create(
            cafe=self.cafe,
            product_id='prod-beshbarmak',
            name='Бешбармак праздничный',
            price=Decimal('10000.00'),
        )

    def test_only_superadmin_can_manage_iiko_config(self):
        url = f'/api/iiko/cafes/{self.cafe.id}/config/'

        self.client.force_authenticate(user=self.manager)
        res = self.client.get(url)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data['has_api_login'])
        self.assertNotIn('test-api-login-secret-1234', str(res.data))

        res_put = self.client.put(url, {'import_mode': 'all', 'is_enabled': True}, format='json')
        self.assertEqual(res_put.status_code, status.HTTP_200_OK)
        self.config.refresh_from_db()
        self.assertEqual(self.config.import_mode, 'all')
        self.assertEqual(self.config.api_login, 'test-api-login-secret-1234')

    def test_webhook_imports_banquet_dishes_and_prepayment_idempotently(self):
        webhook_url = f'/api/iiko/webhook/{self.config.webhook_token}/'
        payload = _sample_banquet_webhook()

        # Неверный Bearer токен отклоняется
        res_bad = self.client.post(
            webhook_url,
            payload,
            format='json',
            HTTP_AUTHORIZATION='Bearer wrong-secret',
        )
        self.assertEqual(res_bad.status_code, status.HTTP_401_UNAUTHORIZED)

        # Валидный вебхук создаёт бронь, блюда (с резолвом имени из номенклатуры) и предоплату
        res = self.client.post(
            webhook_url,
            payload,
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {self.config.webhook_secret}',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(BanquetBooking.objects.count(), 1)

        booking = BanquetBooking.objects.first()
        self.assertEqual(booking.source, 'iiko')
        self.assertEqual(booking.client_name, 'Алибек Нурланов')
        self.assertEqual(booking.hall_info, 'Банкетный зал: Стол 1')
        self.assertEqual(booking.event_status, 'confirmed')
        self.assertEqual(booking.total_price, Decimal('25000.00'))
        self.assertEqual(booking.prepayment, Decimal('8750.00'))
        self.assertEqual(booking.remaining_payment, Decimal('16250.00'))
        self.assertEqual(booking.items.count(), 2)
        self.assertTrue(booking.items.filter(name='Бешбармак праздничный').exists())
        self.assertEqual(booking.prepayment_history.count(), 1)

        # Повторный вебхук обновляет без дублирования брони, блюд и предоплат
        res2 = self.client.post(
            webhook_url,
            _sample_banquet_webhook(prepay_sum=10000.0),
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {self.config.webhook_secret}',
        )
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertEqual(BanquetBooking.objects.count(), 1)
        booking.refresh_from_db()
        self.assertEqual(booking.prepayment, Decimal('10000.00'))
        self.assertEqual(booking.remaining_payment, Decimal('15000.00'))
        self.assertEqual(BookingItem.objects.filter(booking=booking).count(), 2)
        self.assertEqual(PrepaymentHistory.objects.filter(booking=booking).count(), 1)

        # Отмена в iiko переводит заявку в cancelled
        res3 = self.client.post(
            webhook_url,
            _sample_banquet_webhook(is_deleted=True),
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {self.config.webhook_secret}',
        )
        self.assertEqual(res3.status_code, status.HTTP_200_OK)
        booking.refresh_from_db()
        self.assertEqual(booking.event_status, 'cancelled')

    def test_import_mode_filtering_banquets_vs_reserves(self):
        webhook_url = f'/api/iiko/webhook/{self.config.webhook_token}/'
        plain_reserve = _sample_plain_reserve_webhook()

        # В режиме banquets_only обычный резерв игнорируется
        self.client.post(webhook_url, plain_reserve, format='json')
        self.assertEqual(BanquetBooking.objects.count(), 0)
        self.assertEqual(IikoWebhookEvent.objects.first().status, 'ignored')

        # Переключаем режим на reserves_only — резерв импортируется
        self.config.import_mode = 'reserves_only'
        self.config.save()
        self.client.post(webhook_url, plain_reserve, format='json')
        self.assertEqual(BanquetBooking.objects.count(), 1)

        # А банкет в режиме reserves_only игнорируется
        self.client.post(webhook_url, _sample_banquet_webhook(reserve_id='res-banquet-skip'), format='json')
        self.assertEqual(BanquetBooking.objects.count(), 1)

    def test_manager_can_toggle_edit_policy_and_backend_enforces_it(self):
        webhook_url = f'/api/iiko/webhook/{self.config.webhook_token}/'
        self.client.post(webhook_url, _sample_banquet_webhook(), format='json')
        booking = BanquetBooking.objects.first()

        # По умолчанию allow_edit_imported=False → редактирование и отмена запрещены
        self.client.force_authenticate(user=self.manager)
        res_cancel = self.client.post(f'/api/bookings/{booking.id}/cancel/')
        self.assertEqual(res_cancel.status_code, status.HTTP_403_FORBIDDEN)

        res_prepay = self.client.post(
            '/api/prepayment-history/',
            {'booking': booking.id, 'amount': '1000.00', 'comment': 'Доплата'},
            format='json',
        )
        self.assertEqual(res_prepay.status_code, status.HTTP_403_FORBIDDEN)

        # Менеджер другого кафе и ассистент не могут менять политику
        self.client.force_authenticate(user=self.other_manager)
        self.assertEqual(
            self.client.patch(f'/api/iiko/cafes/{self.cafe.id}/edit-policy/', {'allow_edit_imported': True}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(user=self.assistant)
        self.assertEqual(
            self.client.patch(f'/api/iiko/cafes/{self.cafe.id}/edit-policy/', {'allow_edit_imported': True}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Менеджер своего кафе включает редактирование
        self.client.force_authenticate(user=self.manager)
        res_toggle = self.client.patch(
            f'/api/iiko/cafes/{self.cafe.id}/edit-policy/',
            {'allow_edit_imported': True},
            format='json',
        )
        self.assertEqual(res_toggle.status_code, status.HTTP_200_OK)
        self.assertTrue(res_toggle.data['allow_edit_imported'])

        # Теперь предоплата и отмена разрешены
        res_prepay_ok = self.client.post(
            '/api/prepayment-history/',
            {'booking': booking.id, 'amount': '1000.00', 'comment': 'Доплата наличными'},
            format='json',
        )
        self.assertEqual(res_prepay_ok.status_code, status.HTTP_201_CREATED)

    @patch('iiko_integration.views.IikoCloudClient.update_webhook_settings')
    @patch('iiko_integration.views.IikoCloudClient.get_available_restaurant_sections')
    @patch('iiko_integration.views.IikoCloudClient.get_terminal_groups')
    @patch('iiko_integration.views.IikoCloudClient.get_organizations')
    def test_discover_and_register_webhook_endpoints(self, mock_orgs, mock_tgs, mock_sections, mock_register):
        mock_orgs.return_value = [{'id': 'org-uuid-1', 'name': 'Тест Ресторан', 'restaurantAddress': 'Алматы'}]
        mock_tgs.return_value = [{'id': 'tg-uuid-1', 'organizationId': 'org-uuid-1', 'name': 'Основная касса'}]
        mock_sections.return_value = [{'id': 'sec-1', 'name': 'VIP Зал', 'tables': [{'id': 't-1', 'number': 1}]}]
        mock_register.return_value = {'correlationId': 'ok-1'}

        self.client.force_authenticate(user=self.superadmin)
        res_disc = self.client.post(f'/api/iiko/cafes/{self.cafe.id}/discover/', {}, format='json')
        self.assertEqual(res_disc.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_disc.data['organizations']), 1)
        self.assertEqual(len(res_disc.data['restaurant_sections']), 1)

        res_reg = self.client.post(f'/api/iiko/cafes/{self.cafe.id}/register-webhook/', {}, format='json')
        self.assertEqual(res_reg.status_code, status.HTTP_200_OK)
        mock_register.assert_called_once()
