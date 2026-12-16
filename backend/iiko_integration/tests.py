from datetime import datetime, time, timedelta
from decimal import Decimal
from unittest.mock import patch
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import BanquetBooking, BookingItem, Cafe, CafeHall, PrepaymentHistory, User
from iiko_integration.models import IikoNomenclatureItem, IikoOrganizationConfig, IikoSyncRun, IikoWebhookEvent
from iiko_integration.services import sync_upcoming_reserves_for_cafe
from iiko_integration.tasks import dispatch_scheduled_iiko_syncs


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
        cache.clear()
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
        # Из iiko заявка НЕ становится автоматически confirmed — подтверждение только в mEvent
        self.assertEqual(booking.event_status, 'not_confirmed')
        self.assertEqual(booking.iiko_status, 'Confirmed')
        self.assertEqual(booking.total_price, Decimal('25000.00'))
        self.assertEqual(booking.prepayment, Decimal('8750.00'))
        self.assertEqual(booking.remaining_payment, Decimal('16250.00'))
        self.assertEqual(booking.items.count(), 2)
        self.assertTrue(booking.items.filter(name='Бешбармак праздничный').exists())
        self.assertEqual(booking.prepayment_history.count(), 1)

        # Если клиент подтвердил заявку в mEvent, повторный вебхук из iiko сохраняет confirmed
        booking.event_status = 'confirmed'
        booking.save(update_fields=['event_status'])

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
        self.assertEqual(booking.event_status, 'confirmed')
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

    def test_cafe_halls_crud_permissions_and_rename_sync(self):
        halls_url = f'/api/cafes/{self.cafe.id}/halls/'

        # Ассистент не может создавать зал, но может читать
        self.client.force_authenticate(user=self.assistant)
        self.assertEqual(self.client.get(halls_url).status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.post(halls_url, {'name': 'Зал А'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Менеджер другого кафе не имеет доступа вообще
        self.client.force_authenticate(user=self.other_manager)
        self.assertEqual(self.client.get(halls_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.post(halls_url, {'name': 'Чужой зал'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Менеджер своего кафе создаёт зал с цветом и привязкой к столу iiko
        self.client.force_authenticate(user=self.manager)
        res_create = self.client.post(
            halls_url,
            {
                'name': 'Большой зал',
                'capacity': 150,
                'color': '#10b981',
                'iiko_section_id': 'sec-banquet',
                'iiko_table_id': 'table-1',
                'iiko_table_label': 'Банкетный зал — Стол 1',
            },
            format='json',
        )
        self.assertEqual(res_create.status_code, status.HTTP_201_CREATED)
        hall_id = res_create.data['id']

        # Создаём заявку с этим залом и проверяем переименование зала
        booking = BanquetBooking.objects.create(
            cafe=self.cafe,
            hall_id=hall_id,
            client_name='Тест',
            client_phone='+77001112233',
            date='2026-07-01',
            time='18:00:00',
            duration_hours=4,
            number_of_people=50,
            price_per_visitor=10000,
        )
        self.assertEqual(booking.hall_info, 'Большой зал')

        res_rename = self.client.patch(
            f'{halls_url}{hall_id}/',
            {'name': 'Золотой Зал'},
            format='json',
        )
        self.assertEqual(res_rename.status_code, status.HTTP_200_OK)
        booking.refresh_from_db()
        self.assertEqual(booking.hall_info, 'Золотой Зал')

    def test_manager_schedule_access_without_secrets_leak(self):
        schedule_url = f'/api/iiko/cafes/{self.cafe.id}/schedule/'
        runs_url = f'/api/iiko/cafes/{self.cafe.id}/sync-runs/'

        # Ассистент и менеджер другого кафе не имеют доступа к расписанию
        self.client.force_authenticate(user=self.assistant)
        self.assertEqual(self.client.get(schedule_url).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(user=self.other_manager)
        self.assertEqual(self.client.get(schedule_url).status_code, status.HTTP_403_FORBIDDEN)

        # Менеджер своего кафе читает и меняет расписание, но не видит секретов
        self.client.force_authenticate(user=self.manager)
        res_get = self.client.get(schedule_url)
        self.assertEqual(res_get.status_code, status.HTTP_200_OK)
        self.assertNotIn('api_login', res_get.data)
        self.assertNotIn('webhook_secret', res_get.data)
        self.assertNotIn('test-api-login-secret-1234', str(res_get.data))

        res_put = self.client.put(
            schedule_url,
            {
                'auto_sync_enabled': True,
                'sync_interval_hours': 4,
                'sync_window_start': '09:00',
                'sync_window_end': '21:00',
                'sync_days_ahead': 60,
                'sync_days_back': 2,
                'sync_only_mapped_halls': True,
                'import_mode': 'all',
            },
            format='json',
        )
        self.assertEqual(res_put.status_code, status.HTTP_200_OK)
        self.config.refresh_from_db()
        self.assertTrue(self.config.auto_sync_enabled)
        self.assertEqual(self.config.sync_interval_hours, 4)
        self.assertEqual(self.config.sync_days_ahead, 60)
        self.assertTrue(self.config.sync_only_mapped_halls)
        self.assertIsNotNone(self.config.next_sync_at)

        # История запусков также доступна менеджеру
        res_runs = self.client.get(runs_url)
        self.assertEqual(res_runs.status_code, status.HTTP_200_OK)

    def test_iiko_table_mapping_to_cafe_hall_and_only_mapped_filter(self):
        hall = CafeHall.objects.create(
            cafe=self.cafe,
            name='Изумрудный Банкетный Зал',
            capacity=180,
            color='#0ea5e9',
            iiko_section_id='sec-banquet',
            iiko_table_id='table-1',
            iiko_table_label='Банкетный зал — Стол 1',
        )

        webhook_url = f'/api/iiko/webhook/{self.config.webhook_token}/'
        res = self.client.post(
            webhook_url,
            _sample_banquet_webhook(reserve_id='res-mapped-1'),
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {self.config.webhook_secret}',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        booking = BanquetBooking.objects.get(external_id='res-mapped-1')
        self.assertEqual(booking.hall_id, hall.id)
        self.assertEqual(booking.hall_info, 'Изумрудный Банкетный Зал')

        # При sync_only_mapped_halls=True бронь на непривязанный конкретный стол игнорируется
        self.config.sync_only_mapped_halls = True
        self.config.save()

        unmapped_payload = _sample_banquet_webhook(reserve_id='res-unmapped-1')
        unmapped_payload[0]['eventInfo']['reserve']['tableIds'] = ['table-unknown-99']
        self.client.post(
            webhook_url,
            unmapped_payload,
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {self.config.webhook_secret}',
        )
        self.assertFalse(BanquetBooking.objects.filter(external_id='res-unmapped-1').exists())

        # Но если в резерве конкретные столы не указаны (tableIds=[]), он НЕ игнорируется и попадает в таблицу
        no_table_payload = _sample_banquet_webhook(reserve_id='res-no-tables-1')
        no_table_payload[0]['eventInfo']['reserve']['tableIds'] = []
        self.client.post(
            webhook_url,
            no_table_payload,
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {self.config.webhook_secret}',
        )
        self.assertTrue(BanquetBooking.objects.filter(external_id='res-no-tables-1').exists())

        # И если в заведении не настроена привязка конкретных столов, бронь также не игнорируется
        hall.iiko_table_id = ''
        hall.save(update_fields=['iiko_table_id'])
        any_table_payload = _sample_banquet_webhook(reserve_id='res-any-table-1')
        any_table_payload[0]['eventInfo']['reserve']['tableIds'] = ['table-unknown-100']
        self.client.post(
            webhook_url,
            any_table_payload,
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {self.config.webhook_secret}',
        )
        self.assertTrue(BanquetBooking.objects.filter(external_id='res-any-table-1').exists())

    def test_schedule_window_and_dispatch_task(self):
        self.config.auto_sync_enabled = True
        self.config.sync_interval_hours = 4
        self.config.sync_window_start = time(8, 0)
        self.config.sync_window_end = time(22, 0)
        self.config.last_sync_at = None
        self.config.save()

        local_tz = timezone.get_current_timezone()
        daytime = timezone.make_aware(datetime(2026, 6, 15, 12, 0), local_tz)
        nighttime = timezone.make_aware(datetime(2026, 6, 15, 2, 30), local_tz)

        self.assertTrue(self.config.is_within_sync_window(daytime))
        self.assertFalse(self.config.is_within_sync_window(nighttime))
        self.assertTrue(self.config.is_due_for_scheduled_sync(daytime))
        self.assertFalse(self.config.is_due_for_scheduled_sync(nighttime))

        # Если синхронизация была 2 часа назад при интервале 4ч — ещё рано
        self.config.last_sync_at = daytime - timedelta(hours=2)
        self.config.save()
        self.assertFalse(self.config.is_due_for_scheduled_sync(daytime))

        # Если была 5 часов назад — пора
        self.config.last_sync_at = daytime - timedelta(hours=5)
        self.config.save()
        self.assertTrue(self.config.is_due_for_scheduled_sync(daytime))

        with patch('iiko_integration.tasks.timezone.now', return_value=daytime), \
             patch('iiko_integration.tasks.sync_iiko_reserves_task.delay') as mock_delay:
            result = dispatch_scheduled_iiko_syncs()
            self.assertEqual(result['dispatched_cafe_ids'], [self.cafe.id])
            mock_delay.assert_called_once_with(self.cafe.id, trigger='scheduled')

    @patch('iiko_integration.services.IikoCloudClient.get_reserves_by_ids')
    @patch('iiko_integration.services.IikoCloudClient.get_sections_workload')
    @patch('iiko_integration.services.sync_nomenclature_for_cafe')
    def test_scheduled_sync_reconciles_cancellations_and_logs_run(
        self, mock_nom, mock_workload, mock_by_ids
    ):
        future_date = timezone.localdate() + timedelta(days=5)

        # Существующая ранее импортированная бронь, которая исчезнет из активных
        existing = BanquetBooking.objects.create(
            cafe=self.cafe,
            source='iiko',
            external_id='res-to-cancel',
            client_name='Иван',
            client_phone='+77001234567',
            date=future_date,
            time='19:00:00',
            duration_hours=3,
            number_of_people=20,
            price_per_visitor=10000,
            event_status='confirmed',
        )

        mock_nom.return_value = 0
        mock_workload.return_value = {
            'reserves': [{'id': 'res-new-sync'}],
        }
        mock_by_ids.return_value = [
            {
                'id': 'res-new-sync',
                'isDeleted': False,
                'reserve': {
                    'id': 'res-new-sync',
                    'estimatedStartTime': f'{future_date.isoformat()} 18:00:00.000',
                    'durationInMinutes': 180,
                    'guestsCount': 30,
                    'status': 'Confirmed',
                    'tableIds': ['table-1'],
                    'phone': '+77005554433',
                    'customer': {'name': 'Серик'},
                    'order': {'sum': 300000.0, 'items': [], 'payments': []},
                },
            },
            {
                'id': 'res-to-cancel',
                'isDeleted': True,
                'reserve': {'id': 'res-to-cancel', 'status': 'Cancelled'},
            },
        ]

        self.config.auto_sync_enabled = True
        self.config.save()

        date_from = f'{(timezone.localdate() - timedelta(days=1)).isoformat()} 00:00:00.000'
        date_to = f'{(timezone.localdate() + timedelta(days=30)).isoformat()} 23:59:59.000'
        stats = sync_upcoming_reserves_for_cafe(self.config, date_from, date_to, trigger='scheduled')
        self.assertEqual(stats['created'], 1)
        self.assertEqual(stats['cancelled'], 1)

        existing.refresh_from_db()
        self.assertEqual(existing.event_status, 'cancelled')
        self.assertTrue(BanquetBooking.objects.filter(external_id='res-new-sync').exists())

        run = IikoSyncRun.objects.filter(cafe=self.cafe).first()
        self.assertIsNotNone(run)
        self.assertEqual(run.status, 'success')
        self.assertEqual(run.trigger, 'scheduled')
        self.assertEqual(run.created_count, 1)
        self.assertEqual(run.cancelled_count, 1)

    def test_public_calendar_returns_halls_and_booking_hall_colors(self):
        from django.utils.text import slugify
        from transliterate import translit

        self.cafe.public_calendar = True
        self.cafe.save()
        cafe_slug = slugify(translit(self.cafe.name, 'ru', reversed=True))

        hall = CafeHall.objects.create(
            cafe=self.cafe,
            name='VIP-зал',
            capacity=40,
            color='#f59e0b',
            is_active=True,
        )
        CafeHall.objects.create(
            cafe=self.cafe,
            name='Скрытый зал',
            capacity=20,
            color='#ef4444',
            is_active=False,
        )

        target_date = timezone.localdate() + timedelta(days=3)
        BanquetBooking.objects.create(
            cafe=self.cafe,
            hall=hall,
            client_name='Гость',
            client_phone='+77001112233',
            date=target_date,
            time='17:00:00',
            duration_hours=3,
            number_of_people=25,
            price_per_visitor=12000,
            event_status='confirmed',
        )

        res = self.client.get(
            f'/api/cafes/public/{cafe_slug}/',
            {
                'start_date': target_date.isoformat(),
                'end_date': target_date.isoformat(),
            },
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data['halls']), 1)
        self.assertEqual(res.data['halls'][0]['name'], 'VIP-зал')
        self.assertEqual(res.data['halls'][0]['color'], '#f59e0b')

        day_bookings = res.data['bookings'][target_date.isoformat()]
        self.assertEqual(len(day_bookings), 1)
        self.assertEqual(day_bookings[0]['hall_id'], hall.id)
        self.assertEqual(day_bookings[0]['hall_name'], 'VIP-зал')
        self.assertEqual(day_bookings[0]['hall_color'], '#f59e0b')

    @patch('iiko_integration.client.requests.post')
    def test_v2_access_token_per_organization_base_url_normalization_and_org_id(self, mock_post):
        class _FakeResp:
            def __init__(self, payload):
                self._payload = payload
                self.status_code = 200
                self.content = b'{"ok":true}'

            def json(self):
                return self._payload

        def _fake_post(url, json=None, headers=None, timeout=20):
            if url.endswith('/api/v2/access_token'):
                return _FakeResp({'token': 'v2-jwt-token-123', 'correlationId': 'corr-v2'})
            if url.endswith('/api/1/reserve/available_organizations'):
                return _FakeResp({'organizations': [{'id': 'org-uuid-111', 'name': 'Точка 1'}]})
            if url.endswith('/api/1/reserve/available_terminal_groups'):
                return _FakeResp({
                    'terminalGroups': [
                        {'organizationId': 'org-uuid-111', 'items': [{'id': 'tg-1', 'name': 'Касса 1'}]}
                    ]
                })
            if url.endswith('/api/1/reserve/available_restaurant_sections'):
                return _FakeResp({
                    'restaurantSections': [{
                        'id': 'sec-1',
                        'terminalGroupId': 'tg-1',
                        'name': 'Зал 1',
                        'tables': [
                            {'id': 't-1', 'number': 1, 'name': 'Стол 1', 'seatingCapacity': 10, 'isDeleted': False},
                            {'id': 't-del', 'number': 2, 'name': 'Удалённый', 'isDeleted': True},
                        ],
                    }]
                })
            return _FakeResp({})

        mock_post.side_effect = _fake_post

        # 1) Сохраняем реквизиты v2 строго на уровне организации с Base URL .../api/1
        self.client.force_authenticate(user=self.superadmin)
        res_cfg = self.client.put(
            f'/api/iiko/cafes/{self.cafe.id}/config/',
            {
                'is_enabled': True,
                'api_base_url': 'https://api-ru.iiko.services/api/1',
                'api_login': 'cafe-one-api-key-1111',
                'app_id': 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee',
                'client_secret': 'cafe-one-secret-777',
                'iiko_organization_id': 'org-uuid-111',
            },
            format='json',
        )
        self.assertEqual(res_cfg.status_code, status.HTTP_200_OK)
        self.assertTrue(res_cfg.data['has_api_login'])
        self.assertTrue(res_cfg.data['has_app_id'])
        self.assertTrue(res_cfg.data['has_client_secret'])
        self.assertTrue(res_cfg.data['uses_v2_auth'])
        self.assertNotIn('cafe-one-api-key-1111', str(res_cfg.data))
        self.assertNotIn('cafe-one-secret-777', str(res_cfg.data))

        # В БД оба секрета зашифрованы Fernet
        self.config.refresh_from_db()
        self.assertNotIn('cafe-one-api-key-1111', self.config.api_login)
        self.assertEqual(self.config.get_api_login(), 'cafe-one-api-key-1111')
        self.assertNotIn('cafe-one-secret-777', self.config.client_secret_encrypted)
        self.assertEqual(self.config.get_client_secret(), 'cafe-one-secret-777')

        # 2) Другая организация полностью независима и не наследует ключи первой
        other_cfg = IikoOrganizationConfig.objects.create(cafe=self.other_cafe, is_enabled=True)
        self.assertEqual(other_cfg.get_api_login(), '')
        self.assertEqual(other_cfg.get_effective_app_id(), '')
        self.assertEqual(other_cfg.get_client_secret(), '')

        # 3) Discover использует нормализованный URL (без /api/1/api/v2/...) и передаёт organizationIds
        res_disc = self.client.post(f'/api/iiko/cafes/{self.cafe.id}/discover/', {}, format='json')
        self.assertEqual(res_disc.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_disc.data['terminal_groups']), 1)

        # Сохраняем множественный выбор терминалов и залов
        res_multi = self.client.put(
            f'/api/iiko/cafes/{self.cafe.id}/config/',
            {'terminal_group_ids': ['tg-1', 'tg-2'], 'restaurant_section_ids': ['sec-1', 'sec-2']},
            format='json',
        )
        self.assertEqual(res_multi.status_code, status.HTTP_200_OK)
        self.assertEqual(res_multi.data['terminal_group_ids'], ['tg-1', 'tg-2'])
        self.assertEqual(res_multi.data['terminal_group_id'], 'tg-1')
        self.assertEqual(len(res_multi.data['terminal_groups_cache']), 1)

        called_urls = [call.args[0] for call in mock_post.call_args_list]
        self.assertIn('https://api-ru.iiko.services/api/v2/access_token', called_urls)
        self.assertIn('https://api-ru.iiko.services/api/1/reserve/available_organizations', called_urls)
        self.assertIn('https://api-ru.iiko.services/api/1/reserve/available_terminal_groups', called_urls)
        self.assertIn('https://api-ru.iiko.services/api/1/reserve/available_restaurant_sections', called_urls)
        for u in called_urls:
            self.assertNotIn('/api/1/api/', u)

        # Проверяем, что удалённый стол (isDeleted=True) отфильтрован
        self.assertEqual(len(res_disc.data['restaurant_sections'][0]['tables']), 1)
        self.assertEqual(res_disc.data['restaurant_sections'][0]['tables'][0]['id'], 't-1')

        auth_call = [c for c in mock_post.call_args_list if c.args[0].endswith('/api/v2/access_token')][0]
        self.assertEqual(auth_call.kwargs['json'], {
            'apiKey': 'cafe-one-api-key-1111',
            'appId': 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee',
            'clientSecret': 'cafe-one-secret-777',
        })
        tg_call = [c for c in mock_post.call_args_list if c.args[0].endswith('/api/1/reserve/available_terminal_groups')][0]
        self.assertEqual(tg_call.kwargs['json']['organizationIds'], ['org-uuid-111'])

        # 4) Менеджер кафе по-прежнему НЕ получает секреты через /schedule/, но может обновить залы/столы через /refresh-sections/
        self.client.force_authenticate(user=self.manager)
        res_sched = self.client.get(f'/api/iiko/cafes/{self.cafe.id}/schedule/')
        self.assertEqual(res_sched.status_code, status.HTTP_200_OK)
        self.assertNotIn('app_id', res_sched.data)
        self.assertNotIn('client_secret', res_sched.data)
        self.assertNotIn('cafe-one-api-key-1111', str(res_sched.data))
        self.assertNotIn('cafe-one-secret-777', str(res_sched.data))

        res_ref = self.client.post(f'/api/iiko/cafes/{self.cafe.id}/refresh-sections/')
        self.assertEqual(res_ref.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_ref.data['restaurant_sections']), 1)
        self.assertNotIn('cafe-one-api-key-1111', str(res_ref.data))
        self.assertNotIn('cafe-one-secret-777', str(res_ref.data))

    @patch('iiko_integration.client.requests.post')
    def test_terminal_groups_fallback_and_flat_sleep_response(self, mock_post):
        class _Resp:
            def __init__(self, status_code, payload):
                self.status_code = status_code
                self._payload = payload
                self.content = b'{"ok":true}'
                self.text = str(payload)

            def json(self):
                return self._payload

        def _fake_post(url, json=None, headers=None, timeout=20):
            if url.endswith('/api/1/access_token'):
                return _Resp(200, {'token': 'tok-1'})
            if url.endswith('/api/1/reserve/available_terminal_groups'):
                return _Resp(401, {'errorDescription': 'Right api/1/reserve/available_terminal_groups is not allowed for this ApiLogin.'})
            if url.endswith('/api/1/terminal_groups'):
                return _Resp(200, {
                    'terminalGroups': [{'id': 'tg-flat-1', 'organizationId': 'org-1', 'name': 'Основной'}],
                    'terminalGroupsInSleep': [{'id': 'tg-sleep-2', 'organizationId': 'org-1', 'name': 'Банкетный'}],
                })
            return _Resp(200, {})

        mock_post.side_effect = _fake_post
        client = self.config.build_client()
        groups = client.get_terminal_groups(['org-1'])
        self.assertEqual(len(groups), 2)
        self.assertEqual(groups[0]['id'], 'tg-flat-1')
        self.assertEqual(groups[1]['id'], 'tg-sleep-2')
        self.assertIn('(офлайн)', groups[1]['name'])

    @patch('iiko_integration.client.requests.post')
    def test_empty_reserve_endpoints_fallback_and_sleep_ids_parsing(self, mock_post):
        class _Resp:
            def __init__(self, status_code, payload):
                self.status_code = status_code
                self._payload = payload
                self.content = b'{"ok":true}'
                self.text = str(payload)

            def json(self):
                return self._payload

        def _fake_post(url, json=None, headers=None, timeout=20):
            if url.endswith('/api/1/access_token'):
                return _Resp(200, {'token': 'tok-empty-fb'})
            if url.endswith('/api/1/reserve/available_organizations'):
                return _Resp(200, {'organizations': []})
            if url.endswith('/api/1/organizations'):
                return _Resp(200, {'organizations': [{'id': 'org-fb-1', 'name': 'Fallback Org'}]})
            if url.endswith('/api/1/reserve/available_terminal_groups'):
                return _Resp(200, {
                    'terminalGroups': [],
                    'terminalGroupsInSleep': [
                        {'organizationId': 'org-fb-1', 'terminalGroupIds': ['tg-sleep-uuid-1234']},
                    ],
                })
            return _Resp(200, {})

        mock_post.side_effect = _fake_post
        client = self.config.build_client()
        orgs = client.get_organizations()
        self.assertEqual(len(orgs), 1)
        self.assertEqual(orgs[0]['id'], 'org-fb-1')

        groups = client.get_terminal_groups(['org-fb-1'])
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]['id'], 'tg-sleep-uuid-1234')
        self.assertIn('(офлайн)', groups[0]['name'])

    def test_booking_persists_full_iiko_metadata_fields(self):
        payload = _sample_banquet_webhook(reserve_id='res-full-meta-1')
        payload[0]['eventInfo']['externalNumber'] = 'BNQ-77'
        payload[0]['eventInfo']['reserve']['shouldRemind'] = True
        payload[0]['eventInfo']['reserve']['guestsComingTime'] = '2026-06-20 19:15:00.000'
        payload[0]['eventInfo']['reserve']['cancelReason'] = ''

        webhook_url = f'/api/iiko/webhook/{self.config.webhook_token}/'
        res = self.client.post(
            webhook_url,
            payload,
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {self.config.webhook_secret}',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        booking = BanquetBooking.objects.get(external_id='res-full-meta-1')
        self.assertEqual(booking.section_name, 'Банкетный зал')
        self.assertEqual(booking.table_info, 'Стол 1')
        self.assertEqual(booking.table_ids, ['table-1'])
        self.assertEqual(booking.external_number, 'BNQ-77')
        self.assertEqual(booking.iiko_status, 'Confirmed')
        self.assertTrue(booking.should_remind)
        self.assertIsNotNone(booking.guests_coming_time)
        self.assertEqual(booking.iiko_raw_data.get('id'), 'res-full-meta-1')

        self.client.force_authenticate(user=self.superadmin)
        list_res = self.client.get('/api/bookings/')
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        row = [b for b in list_res.data if b['external_id'] == 'res-full-meta-1'][0]
        self.assertEqual(row['section_name'], 'Банкетный зал')
        self.assertEqual(row['table_info'], 'Стол 1')
        self.assertEqual(row['external_number'], 'BNQ-77')
        self.assertEqual(row['iiko_status'], 'Confirmed')

    @patch('iiko_integration.views.sync_iiko_reserves_task.delay')
    def test_manual_sync_endpoint_accepts_and_validates_custom_date_range(self, mock_delay):
        mock_delay.return_value.id = 'task-uuid-custom-1'
        self.client.force_authenticate(user=self.manager)
        url = f'/api/iiko/cafes/{self.cafe.id}/sync/'

        # Некорректный порядок дат
        res_bad = self.client.post(url, {'date_from': '2026-12-20', 'date_to': '2026-12-10'}, format='json')
        self.assertEqual(res_bad.status_code, status.HTTP_400_BAD_REQUEST)

        # Слишком большой диапазон (> 366 дней)
        res_too_long = self.client.post(url, {'date_from': '2026-01-01', 'date_to': '2028-01-01'}, format='json')
        self.assertEqual(res_too_long.status_code, status.HTTP_400_BAD_REQUEST)

        # Валидный диапазон
        res_ok = self.client.post(url, {'date_from': '2026-12-01', 'date_to': '2026-12-31'}, format='json')
        self.assertEqual(res_ok.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(res_ok.data['date_from'], '2026-12-01')
        self.assertEqual(res_ok.data['date_to'], '2026-12-31')
        mock_delay.assert_called_once_with(
            self.cafe.id,
            days_ahead=None,
            days_back=None,
            trigger='manual',
            date_from='2026-12-01',
            date_to='2026-12-31',
        )

    def test_webhook_ignores_reserves_from_unselected_sections_and_terminals(self):
        self.config.terminal_group_ids = ['tg-elegant']
        self.config.restaurant_section_ids = ['sec-elegant']
        self.config.restaurant_sections_cache = [
            {
                'id': 'sec-elegant',
                'terminalGroupId': 'tg-elegant',
                'name': 'Банкетный зал Элегант',
                'tables': [
                    {
                        'id': 'fee9da3e-f753-40b7-abbe-abfa4690d6e0',
                        'posId': 'b5e4313e-1063-40f1-a0ee-ee8ab2328c63',
                        'number': 1,
                        'name': 'Стол 1',
                    }
                ],
            }
        ]
        self.config.save()

        webhook_url = f'/api/iiko/webhook/{self.config.webhook_token}/'
        auth_header = f'Bearer {self.config.webhook_secret}'

        # 1) Вебхук со столом из другого терминала/невыбранного зала (отсутствует в кэше выбранного зала)
        other_table_payload = _sample_banquet_webhook(reserve_id='res-other-hall-1')
        other_table_payload[0]['eventInfo']['reserve']['tableIds'] = ['ed0d976a-ef58-495a-019c-f5f336090077']
        res1 = self.client.post(webhook_url, other_table_payload, format='json', HTTP_AUTHORIZATION=auth_header)
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.assertFalse(BanquetBooking.objects.filter(external_id='res-other-hall-1').exists())
        self.assertEqual(IikoWebhookEvent.objects.order_by('-id').first().status, 'ignored')

        # 2) Вебхук с явным terminalGroupId другого терминала (даже без tableIds)
        other_tg_payload = _sample_banquet_webhook(reserve_id='res-other-tg-1')
        other_tg_payload[0]['eventInfo']['terminalGroupId'] = 'tg-other-restaurant-floor'
        other_tg_payload[0]['eventInfo']['reserve']['tableIds'] = []
        res2 = self.client.post(webhook_url, other_tg_payload, format='json', HTTP_AUTHORIZATION=auth_header)
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertFalse(BanquetBooking.objects.filter(external_id='res-other-tg-1').exists())
        self.assertEqual(IikoWebhookEvent.objects.order_by('-id').first().status, 'ignored')

        # 3) Вебхук только с выбранным терминалом (без выбранных секций) и неизвестным столом -> тоже игнорируется
        self.config.restaurant_section_ids = []
        self.config.save(update_fields=['restaurant_section_ids'])
        other_table_tg_only = _sample_banquet_webhook(reserve_id='res-other-tg-table-1')
        other_table_tg_only[0]['eventInfo']['reserve']['tableIds'] = ['unknown-table-from-tg-2']
        res3 = self.client.post(webhook_url, other_table_tg_only, format='json', HTTP_AUTHORIZATION=auth_header)
        self.assertEqual(res3.status_code, status.HTTP_200_OK)
        self.assertFalse(BanquetBooking.objects.filter(external_id='res-other-tg-table-1').exists())
        self.assertEqual(IikoWebhookEvent.objects.order_by('-id').first().status, 'ignored')

        # 4) Вебхук со столом из выбранного зала «Банкетный зал Элегант» успешно импортируется
        self.config.restaurant_section_ids = ['sec-elegant']
        self.config.save(update_fields=['restaurant_section_ids'])
        valid_payload = _sample_banquet_webhook(reserve_id='res-elegant-ok-1')
        valid_payload[0]['eventInfo']['terminalGroupId'] = 'tg-elegant'
        valid_payload[0]['eventInfo']['reserve']['tableIds'] = ['b5e4313e-1063-40f1-a0ee-ee8ab2328c63']
        res4 = self.client.post(webhook_url, valid_payload, format='json', HTTP_AUTHORIZATION=auth_header)
        self.assertEqual(res4.status_code, status.HTTP_200_OK)
        booking = BanquetBooking.objects.get(external_id='res-elegant-ok-1')
        self.assertEqual(booking.section_name, 'Банкетный зал Элегант')
        self.assertEqual(booking.table_info, 'Стол 1')

    @patch('iiko_integration.services.time_mod.sleep', return_value=None)
    @patch('iiko_integration.services.IikoCloudClient.get_reserves_by_ids')
    @patch('iiko_integration.services.IikoCloudClient.create_reserve')
    def test_push_booking_to_iiko_and_webhook_deduplication(
        self,
        mock_create_reserve,
        mock_get_by_ids,
        _mock_sleep,
    ):
        self.config.terminal_group_ids = ['tg-elegant']
        self.config.terminal_groups_cache = [{'id': 'tg-elegant', 'name': 'Основной терминал'}]
        self.config.restaurant_section_ids = ['sec-elegant']
        self.config.restaurant_sections_cache = [
            {
                'id': 'sec-elegant',
                'terminalGroupId': 'tg-elegant',
                'name': 'Банкетный зал Элегант',
                'tables': [{'id': 'tbl-elegant-1', 'number': 1, 'name': 'Стол 1'}],
            }
        ]
        self.config.allow_edit_imported = False
        self.config.save()

        hall = CafeHall.objects.create(
            cafe=self.cafe,
            name='Зал Элегант',
            capacity=200,
            color='#10b981',
            iiko_section_id='sec-elegant',
            iiko_table_id='tbl-elegant-1',
            iiko_table_label='Банкетный зал Элегант — Стол 1',
        )

        booking = BanquetBooking.objects.create(
            cafe=self.cafe,
            hall=hall,
            source='manual',
            client_name='Асхат Сериков',
            client_phone='87081234567',
            client_email='askhat@example.com',
            event_name='Свадьба',
            date='2026-08-15',
            time='18:00:00',
            duration_hours=5,
            number_of_people=120,
            price_per_visitor=Decimal('15000.00'),
            prepayment=Decimal('300000.00'),
            discount_type='percent',
            discount=Decimal('10'),
            client_comment='Торт вынести в 21:00',
            event_status='confirmed',
        )

        # 1) Ассистент и менеджер другого кафе не имеют доступа к push-options и push
        options_url = f'/api/iiko/bookings/{booking.id}/push-options/'
        push_url = f'/api/iiko/bookings/{booking.id}/push/'

        self.client.force_authenticate(user=self.assistant)
        self.assertEqual(self.client.get(options_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(push_url, {}, format='json').status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.other_manager)
        self.assertEqual(self.client.get(options_url).status_code, status.HTTP_403_FORBIDDEN)

        # 2) Менеджер своего кафе получает предзаполненные параметры
        self.client.force_authenticate(user=self.manager)
        opt_res = self.client.get(options_url)
        self.assertEqual(opt_res.status_code, status.HTTP_200_OK)
        self.assertTrue(opt_res.data['configured'])
        self.assertEqual(opt_res.data['default_terminal_group_id'], 'tg-elegant')
        self.assertEqual(opt_res.data['default_table_ids'], ['tbl-elegant-1'])
        self.assertEqual(opt_res.data['normalized_phone'], '+77081234567')
        self.assertIn('Свадьба', opt_res.data['default_comment'])
        self.assertIn('300 000', opt_res.data['default_comment'])

        # 3) Отправляем заявку в iiko (сначала InProgress -> polling -> Success)
        mock_create_reserve.return_value = {
            'correlationId': 'corr-push-1',
            'reserveInfo': {
                'id': 'iiko-created-uuid-1',
                'creationStatus': 'InProgress',
            },
        }
        mock_get_by_ids.return_value = [
            {
                'id': 'iiko-created-uuid-1',
                'creationStatus': 'Success',
                'externalNumber': f'MEVENT-{booking.id}',
                'reserve': {
                    'id': 'iiko-created-uuid-1',
                    'status': 'New',
                    'tableIds': ['tbl-elegant-1'],
                    'estimatedStartTime': '2026-08-15 18:00:00.000',
                    'durationInMinutes': 300,
                    'guestsCount': 120,
                    'phone': '+77081234567',
                    'customer': {'name': 'Асхат', 'surname': 'Сериков'},
                    'eventType': 'Свадьба',
                },
            }
        ]

        push_res = self.client.post(
            push_url,
            {
                'terminal_group_id': 'tg-elegant',
                'table_ids': ['tbl-elegant-1'],
                'comment': 'Свадьба | Предоплата 300 000 ₸',
                'should_remind': True,
            },
            format='json',
        )
        self.assertEqual(push_res.status_code, status.HTTP_200_OK)
        self.assertEqual(push_res.data['reserve_id'], 'iiko-created-uuid-1')
        self.assertEqual(push_res.data['creation_status'], 'Success')

        sent_payload = mock_create_reserve.call_args.args[0]
        self.assertEqual(sent_payload['organizationId'], self.config.iiko_organization_id)
        self.assertEqual(sent_payload['terminalGroupId'], 'tg-elegant')
        self.assertEqual(sent_payload['tableIds'], ['tbl-elegant-1'])
        self.assertEqual(sent_payload['phone'], '+77081234567')
        self.assertEqual(sent_payload['estimatedStartTime'], '2026-08-15 18:00:00.000')
        self.assertEqual(sent_payload['durationInMinutes'], 300)
        self.assertEqual(sent_payload['guests'], {'count': 120})
        self.assertEqual(sent_payload['guestsCount'], 120)
        self.assertEqual(sent_payload['customer']['name'], 'Асхат')
        self.assertEqual(sent_payload['customer']['surname'], 'Сериков')

        booking.refresh_from_db()
        self.assertEqual(booking.external_id, 'iiko-created-uuid-1')
        self.assertEqual(booking.source, 'manual')
        self.assertTrue(booking.is_editable())
        self.assertEqual(booking.section_name, 'Банкетный зал Элегант')
        self.assertEqual(booking.table_info, 'Стол 1')

        # 4) Повторная отправка той же заявки запрещена
        dup_res = self.client.post(push_url, {'table_ids': ['tbl-elegant-1']}, format='json')
        self.assertEqual(dup_res.status_code, status.HTTP_400_BAD_REQUEST)

        # 5) Приход вебхука ReserveUpdate от iiko по этому же external_id не создаёт дубль и сохраняет source='manual' и финансы
        webhook_url = f'/api/iiko/webhook/{self.config.webhook_token}/'
        wh_payload = [
            {
                'eventType': 'ReserveUpdate',
                'organizationId': self.config.iiko_organization_id,
                'eventInfo': {
                    'id': 'iiko-created-uuid-1',
                    'terminalGroupId': 'tg-elegant',
                    'isDeleted': False,
                    'reserve': {
                        'id': 'iiko-created-uuid-1',
                        'status': 'Confirmed',
                        'tableIds': ['tbl-elegant-1'],
                        'estimatedStartTime': '2026-08-15 18:00:00.000',
                        'durationInMinutes': 300,
                        'guestsCount': 120,
                        'phone': '+77081234567',
                        'customer': {'name': 'Асхат', 'surname': 'Сериков'},
                    },
                },
            }
        ]
        wh_res = self.client.post(
            webhook_url,
            wh_payload,
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {self.config.webhook_secret}',
        )
        self.assertEqual(wh_res.status_code, status.HTTP_200_OK)
        self.assertEqual(BanquetBooking.objects.filter(cafe=self.cafe).count(), 1)
        booking.refresh_from_db()
        self.assertEqual(booking.source, 'manual')
        self.assertTrue(booking.is_editable())
        self.assertEqual(booking.iiko_status, 'Confirmed')
        self.assertEqual(booking.prepayment, Decimal('300000.00'))
        self.assertEqual(booking.discount, Decimal('10'))
        self.assertEqual(booking.event_name, 'Свадьба')

    @patch('iiko_integration.services.IikoCloudClient.create_reserve')
    def test_push_booking_handles_iiko_front_error_without_saving_external_id(self, mock_create_reserve):
        self.config.terminal_group_ids = ['tg-1']
        self.config.save()

        booking = BanquetBooking.objects.create(
            cafe=self.cafe,
            source='manual',
            client_name='Тест Гость',
            client_phone='+77001112233',
            event_name='Юбилей',
            date='2026-08-20',
            time='19:00:00',
            duration_hours=3,
            number_of_people=20,
            price_per_visitor=Decimal('10000.00'),
        )

        mock_create_reserve.return_value = {
            'correlationId': 'corr-err-1',
            'reserveInfo': {
                'id': 'iiko-failed-uuid',
                'creationStatus': 'Error',
                'errorInfo': {
                    'code': 'TableAlreadyReserved',
                    'message': 'Выбранный стол уже занят на это время',
                },
            },
        }

        self.client.force_authenticate(user=self.manager)
        res = self.client.post(
            f'/api/iiko/bookings/{booking.id}/push/',
            {'terminal_group_id': 'tg-1', 'table_ids': ['table-1']},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('уже занят', res.data['error'])

        booking.refresh_from_db()
        self.assertFalse(booking.external_id)

    @patch('iiko_integration.client.requests.post')
    def test_terminal_status_endpoint_and_push_options_is_alive(self, mock_post):
        class _Resp:
            def __init__(self, payload):
                self.status_code = 200
                self._payload = payload
                self.content = b'{"ok":true}'

            def json(self):
                return self._payload

        def _fake_post(url, json=None, headers=None, timeout=20):
            if url.endswith('/api/1/access_token'):
                return _Resp({'token': 'tok-alive-1'})
            if url.endswith('/api/1/terminal_groups/is_alive'):
                return _Resp({
                    'correlationId': 'corr-alive',
                    'isAliveStatus': [
                        {'terminalGroupId': 'tg-offline', 'isAlive': False},
                        {'terminalGroupId': 'tg-online', 'isAlive': True},
                    ],
                })
            return _Resp({})

        mock_post.side_effect = _fake_post

        self.config.terminal_group_ids = ['tg-offline']
        self.config.terminal_groups_cache = [
            {'id': 'tg-offline', 'name': 'Элегант Ресторан'},
            {'id': 'tg-online', 'name': 'Kafe'},
        ]
        self.config.save()

        # Ассистент и менеджер другого кафе не имеют доступа
        url = f'/api/iiko/cafes/{self.cafe.id}/terminal-status/'
        self.client.force_authenticate(user=self.assistant)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(user=self.other_manager)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)

        # Менеджер своего кафе получает live isAlive и кэш обновляется
        self.client.force_authenticate(user=self.manager)
        res = self.client.get(url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        by_id = {tg['id']: tg['isAlive'] for tg in res.data['terminal_groups']}
        self.assertIs(by_id['tg-offline'], False)
        self.assertIs(by_id['tg-online'], True)

        self.config.refresh_from_db()
        cached_by_id = {tg['id']: tg['isAlive'] for tg in self.config.terminal_groups_cache}
        self.assertIs(cached_by_id['tg-offline'], False)
        self.assertIs(cached_by_id['tg-online'], True)
