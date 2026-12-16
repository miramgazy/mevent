from datetime import date as date_cls
import hmac
import logging
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import BanquetBooking, Cafe
from accounts.permissions import IsSuperAdmin
from accounts.serializers import BanquetBookingSerializer
from .client import IikoApiError, IikoCloudClient
from .models import IikoOrganizationConfig, IikoSyncRun, IikoWebhookEvent
from .serializers import (
    IikoEditPolicySerializer,
    IikoOrganizationConfigSerializer,
    IikoScheduleConfigSerializer,
    IikoSyncRunSerializer,
    IikoWebhookEventSerializer,
)
from .services import (
    check_pushed_booking_status,
    enrich_terminal_groups_with_alive_status,
    get_push_options_for_booking,
    push_booking_to_iiko,
)
from .tasks import process_iiko_webhook_task, sync_iiko_reserves_task

logger = logging.getLogger(__name__)


def _get_or_create_config(cafe_id: int) -> IikoOrganizationConfig:
    cafe = get_object_or_404(Cafe, pk=cafe_id)
    config, _ = IikoOrganizationConfig.objects.get_or_create(cafe=cafe)
    return config


def _can_manage_cafe_schedule(user, cafe_id: int) -> bool:
    if user.is_superuser:
        return True
    return user.role == 'admin' and user.cafe_id == cafe_id


class IikoModuleStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({'enabled': True})


class IikoCafeConfigView(APIView):
    """
    Только суперадмин управляет API-ключом, ID организации и подключением iikoCloud.
    """

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def get(self, request, cafe_id):
        config = _get_or_create_config(cafe_id)
        serializer = IikoOrganizationConfigSerializer(config, context={'request': request})
        return Response(serializer.data)

    def put(self, request, cafe_id):
        config = _get_or_create_config(cafe_id)
        serializer = IikoOrganizationConfigSerializer(
            config,
            data=request.data,
            partial=True,
            context={'request': request},
        )
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class IikoCafeScheduleView(APIView):
    """
    Настройка расписания выгрузки и режимов импорта.
    Доступна суперадмину и администратору (менеджеру) своего заведения (без доступа к API-ключу iiko).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, cafe_id):
        if not _can_manage_cafe_schedule(request.user, cafe_id):
            return Response({'error': 'Нет доступа к настройкам этого заведения.'}, status=status.HTTP_403_FORBIDDEN)
        config = _get_or_create_config(cafe_id)
        return Response(IikoScheduleConfigSerializer(config).data)

    def put(self, request, cafe_id):
        if not _can_manage_cafe_schedule(request.user, cafe_id):
            return Response({'error': 'Нет прав на изменение расписания выгрузки.'}, status=status.HTTP_403_FORBIDDEN)
        config = _get_or_create_config(cafe_id)
        serializer = IikoScheduleConfigSerializer(config, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class IikoDiscoverView(APIView):
    """
    Проверяет api_login в iikoCloud и возвращает список организаций, терминальных групп, залов и столов.
    """

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request, cafe_id):
        config = _get_or_create_config(cafe_id)
        api_login = (request.data.get('api_login') or config.get_api_login() or '').strip()
        api_base_url = (request.data.get('api_base_url') or config.api_base_url or 'https://api-ru.iiko.services/api/1').strip()
        app_id = (request.data.get('app_id') or config.app_id or '').strip()
        client_secret = (request.data.get('client_secret') or config.get_client_secret() or '').strip()
        selected_org_id = (request.data.get('iiko_organization_id') or config.iiko_organization_id or '').strip()

        if not api_login:
            return Response(
                {'error': 'Введите iiko API Login (apiKey) для этой организации перед проверкой подключения.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        client = config.build_client(
            api_login=api_login,
            api_base_url=api_base_url,
            app_id=app_id,
            client_secret=client_secret,
        )
        logger.info(
            "iiko discover started for cafe=%s base_url=%s auth_v2=%s selected_org=%s",
            cafe_id,
            client.base_url,
            client.use_v2_auth,
            selected_org_id or '(auto)',
        )
        try:
            try:
                organizations = client.get_organizations()
            except IikoApiError:
                if selected_org_id:
                    organizations = client.get_organizations([selected_org_id])
                else:
                    raise

            org_ids = [o['id'] for o in organizations if o.get('id')]
            if selected_org_id:
                target_org_ids = [selected_org_id]
            else:
                target_org_ids = org_ids[:1]

            terminal_groups = client.get_terminal_groups(target_org_ids) if target_org_ids else []
            if target_org_ids and terminal_groups:
                terminal_groups, _ = enrich_terminal_groups_with_alive_status(
                    client,
                    target_org_ids[0],
                    terminal_groups,
                )
            tg_ids = [tg['id'] for tg in terminal_groups if tg.get('id')]
            sections = client.get_available_restaurant_sections(tg_ids) if tg_ids else []

            total_tables = sum(len(s.get('tables') or []) for s in sections)
            logger.info(
                "iiko discover completed for cafe=%s: orgs=%d target_orgs=%s terminal_groups=%d sections=%d tables=%d",
                cafe_id,
                len(organizations),
                target_org_ids,
                len(terminal_groups),
                len(sections),
                total_tables,
            )

            update_fields = ['last_error']
            config.last_error = ''
            config.terminal_groups_cache = terminal_groups
            update_fields.append('terminal_groups_cache')
            config.restaurant_sections_cache = sections
            update_fields.append('restaurant_sections_cache')
            config.save(update_fields=update_fields)

            return Response({
                'organizations': [
                    {'id': o.get('id'), 'name': o.get('name', ''), 'restaurantAddress': o.get('restaurantAddress', '')}
                    for o in organizations
                ],
                'selected_organization_id': target_org_ids[0] if target_org_ids else '',
                'terminal_groups': terminal_groups,
                'restaurant_sections': sections,
            })
        except IikoApiError as exc:
            logger.warning("iiko discover failed for cafe %s: %s", cafe_id, exc)
            config.last_error = str(exc)
            config.save(update_fields=['last_error'])
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class IikoRefreshSectionsView(APIView):
    """
    Загружает и кэширует доступные залы (секции) и столы из iikoCloud.
    Доступно суперадмину и администратору своего заведения (без раскрытия ключей).
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, cafe_id):
        if not _can_manage_cafe_schedule(request.user, cafe_id):
            return Response({'error': 'Нет прав на обновление залов из iiko.'}, status=status.HTTP_403_FORBIDDEN)

        config = _get_or_create_config(cafe_id)
        if not config.is_enabled:
            return Response({'error': 'Интеграция iikoCloud выключена для этого заведения.'}, status=status.HTTP_400_BAD_REQUEST)
        if not config.get_api_login() or not config.iiko_organization_id:
            return Response(
                {'error': 'Не заполнены реквизиты iikoCloud (apiKey и organizationId). Обратитесь к суперадминистратору.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        client = config.build_client()
        logger.info("iiko refresh-sections started for cafe=%s org=%s", cafe_id, config.iiko_organization_id)
        try:
            tg_ids = config.get_effective_terminal_group_ids()
            terminal_groups = list(config.terminal_groups_cache or [])
            if not tg_ids or not terminal_groups:
                fetched_tgs = client.get_terminal_groups([config.iiko_organization_id])
                if fetched_tgs:
                    terminal_groups = fetched_tgs
                if not tg_ids:
                    tg_ids = [tg['id'] for tg in terminal_groups if tg.get('id')]
                    if len(tg_ids) == 1:
                        config.terminal_group_id = tg_ids[0]
                        config.terminal_group_ids = [tg_ids[0]]

            if terminal_groups:
                terminal_groups, _ = enrich_terminal_groups_with_alive_status(
                    client,
                    config.iiko_organization_id,
                    terminal_groups,
                )
                config.terminal_groups_cache = terminal_groups

            sections = client.get_available_restaurant_sections(tg_ids) if tg_ids else []
            total_tables = sum(len(s.get('tables') or []) for s in sections)
            logger.info(
                "iiko refresh-sections completed for cafe=%s: terminal_groups=%d sections=%d tables=%d",
                cafe_id,
                len(tg_ids),
                len(sections),
                total_tables,
            )
            config.restaurant_sections_cache = sections
            config.last_error = ''
            config.save(update_fields=[
                'terminal_group_id',
                'terminal_group_ids',
                'terminal_groups_cache',
                'restaurant_sections_cache',
                'last_error',
            ])
            return Response({
                'terminal_groups': config.terminal_groups_cache,
                'restaurant_sections': sections,
                'message': f'Загружено залов iiko: {len(sections)}, столов: {total_tables}.',
            })
        except IikoApiError as exc:
            logger.warning("iiko refresh-sections failed for cafe %s: %s", cafe_id, exc)
            config.last_error = str(exc)
            config.save(update_fields=['last_error'])
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class IikoRegisterWebhookView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request, cafe_id):
        config = _get_or_create_config(cafe_id)
        if not config.get_effective_api_login() or not config.iiko_organization_id:
            return Response(
                {'error': 'Сначала сохраните iiko API Login (apiKey) и выберите организацию iikoCloud.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        custom_uri = (request.data.get('webhook_url') or '').strip()
        webhook_url = custom_uri or request.build_absolute_uri(f"/api/iiko/webhook/{config.webhook_token}/")

        client = config.build_client()
        try:
            client.update_webhook_settings(
                organization_id=config.iiko_organization_id,
                webhooks_uri=webhook_url,
                auth_token=config.webhook_secret,
            )
            config.webhook_registered_at = timezone.now()
            config.last_error = ''
            config.save(update_fields=['webhook_registered_at', 'last_error'])
            serializer = IikoOrganizationConfigSerializer(config, context={'request': request})
            return Response({
                'message': 'Вебхук успешно зарегистрирован в iikoCloud.',
                'config': serializer.data,
            })
        except IikoApiError as exc:
            logger.warning("iiko register-webhook failed for cafe %s: %s", cafe_id, exc)
            config.last_error = str(exc)
            config.save(update_fields=['last_error'])
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class IikoManualSyncView(APIView):
    """
    Запускает фоновую синхронизацию номенклатуры и предстоящих банкетов/резервов через Celery.
    Доступно суперадмину и администратору своего заведения.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, cafe_id):
        if not _can_manage_cafe_schedule(request.user, cafe_id):
            return Response({'error': 'Нет прав на запуск синхронизации для этого заведения.'}, status=status.HTTP_403_FORBIDDEN)

        config = _get_or_create_config(cafe_id)
        if not config.is_enabled:
            return Response({'error': 'Модуль iikoCloud выключен для этого кафе.'}, status=status.HTTP_400_BAD_REQUEST)
        if not config.get_effective_api_login() or not config.iiko_organization_id:
            return Response(
                {'error': 'Интеграция iikoCloud не настроена (обратитесь к суперадмину).'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_date_from = (request.data.get('date_from') or '').strip()
        raw_date_to = (request.data.get('date_to') or '').strip()
        date_from_iso = None
        date_to_iso = None

        if raw_date_from or raw_date_to:
            if not raw_date_from or not raw_date_to:
                return Response(
                    {'error': 'Укажите обе даты периода: «Дата с» и «Дата по».'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                parsed_from = date_cls.fromisoformat(raw_date_from[:10])
                parsed_to = date_cls.fromisoformat(raw_date_to[:10])
            except ValueError:
                return Response(
                    {'error': 'Неверный формат даты. Используйте формат ГГГГ-ММ-ДД.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if parsed_to < parsed_from:
                return Response(
                    {'error': 'Дата окончания не может быть раньше даты начала.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if (parsed_to - parsed_from).days > 366:
                return Response(
                    {'error': 'Максимальный период ручной выгрузки — 366 дней.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            date_from_iso = parsed_from.isoformat()
            date_to_iso = parsed_to.isoformat()

        days_ahead = request.data.get('days_ahead')
        days_back = request.data.get('days_back')
        task = sync_iiko_reserves_task.delay(
            config.cafe_id,
            days_ahead=int(days_ahead) if days_ahead is not None else None,
            days_back=int(days_back) if days_back is not None else None,
            trigger='manual',
            date_from=date_from_iso,
            date_to=date_to_iso,
        )
        period_note = f' ({date_from_iso} — {date_to_iso})' if date_from_iso and date_to_iso else ''
        return Response({
            'message': f'Синхронизация с iikoCloud{period_note} поставлена в очередь.',
            'task_id': task.id,
            'date_from': date_from_iso,
            'date_to': date_to_iso,
        }, status=status.HTTP_202_ACCEPTED)


class IikoSyncRunsListView(APIView):
    """
    Последние 20 запусков синхронизации (ручных и по расписанию).
    Доступно суперадмину и администратору своего заведения.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, cafe_id):
        if not _can_manage_cafe_schedule(request.user, cafe_id):
            return Response({'error': 'Нет доступа к журналу синхронизации.'}, status=status.HTTP_403_FORBIDDEN)
        cafe = get_object_or_404(Cafe, pk=cafe_id)
        runs = IikoSyncRun.objects.filter(cafe=cafe)[:20]
        return Response(IikoSyncRunSerializer(runs, many=True).data)


class IikoWebhookEventsListView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def get(self, request, cafe_id):
        cafe = get_object_or_404(Cafe, pk=cafe_id)
        events = IikoWebhookEvent.objects.filter(cafe=cafe)[:30]
        serializer = IikoWebhookEventSerializer(events, many=True)
        return Response(serializer.data)


class IikoEditPolicyView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, cafe_id):
        if not _can_manage_cafe_schedule(request.user, cafe_id):
            return Response({'error': 'Нет прав на просмотр политики редактирования.'}, status=status.HTTP_403_FORBIDDEN)
        config = _get_or_create_config(cafe_id)
        return Response({
            'cafe_id': cafe_id,
            'is_enabled': config.is_enabled,
            'allow_edit_imported': config.allow_edit_imported,
        })

    def patch(self, request, cafe_id):
        if not _can_manage_cafe_schedule(request.user, cafe_id):
            return Response(
                {'error': 'Только менеджер заведения или суперадмин может менять право редактирования.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        config = _get_or_create_config(cafe_id)
        serializer = IikoEditPolicySerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        config.allow_edit_imported = serializer.validated_data['allow_edit_imported']
        config.save(update_fields=['allow_edit_imported', 'updated_at'])
        return Response({
            'cafe_id': cafe_id,
            'is_enabled': config.is_enabled,
            'allow_edit_imported': config.allow_edit_imported,
        })


class IikoWebhookReceiverView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def _verify_auth_token(self, request, config: IikoOrganizationConfig) -> bool:
        expected = config.webhook_secret
        if not expected:
            return True

        auth_header = (request.headers.get('Authorization') or '').strip()
        if not auth_header:
            return True

        token = auth_header[7:].strip() if auth_header.lower().startswith('bearer ') else auth_header
        return hmac.compare_digest(token, expected)

    def post(self, request, webhook_token):
        config = IikoOrganizationConfig.objects.select_related('cafe').filter(
            webhook_token=webhook_token
        ).first()
        if config is None:
            return Response({'error': 'Invalid webhook token'}, status=status.HTTP_404_NOT_FOUND)

        if not self._verify_auth_token(request, config):
            return Response({'error': 'Unauthorized webhook signature'}, status=status.HTTP_401_UNAUTHORIZED)

        raw_data = request.data
        events = raw_data if isinstance(raw_data, list) else [raw_data]

        queued_ids = []
        for item in events:
            if not isinstance(item, dict):
                continue
            event_info = item.get('eventInfo') if isinstance(item.get('eventInfo'), dict) else {}
            reserve_obj = event_info.get('reserve') if isinstance(event_info.get('reserve'), dict) else {}
            ext_id = str(event_info.get('id') or reserve_obj.get('id') or '')[:100]

            event = IikoWebhookEvent.objects.create(
                cafe=config.cafe,
                event_type=str(item.get('eventType') or '')[:64],
                correlation_id=str(item.get('correlationId') or '')[:100],
                external_reserve_id=ext_id,
                payload=item,
                status='queued',
            )
            process_iiko_webhook_task.delay(event.id)
            queued_ids.append(event.id)

        return Response({'status': 'ok', 'queued': len(queued_ids)}, status=status.HTTP_200_OK)


class IikoBookingPushOptionsView(APIView):
    """
    Возвращает предзаполненные параметры (терминалы, залы/столы, комментарий)
    для модального окна отправки заявки в iikoCloud.
    Доступно суперадмину и администратору (менеджеру) заведения.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, booking_id):
        booking = get_object_or_404(
            BanquetBooking.objects.select_related('cafe', 'hall'),
            pk=booking_id,
        )
        if not _can_manage_cafe_schedule(request.user, booking.cafe_id):
            return Response(
                {'error': 'Нет прав на отправку заявок этого заведения в iikoCloud.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        config = _get_or_create_config(booking.cafe_id)
        return Response(get_push_options_for_booking(booking, config))


class IikoBookingPushView(APIView):
    """
    Создаёт новый банкет/резерв в iikoCloud (/api/1/reserve/create) из заявки mEvent.
    Сохраняет external_id и оставляет source='manual'.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, booking_id):
        booking = get_object_or_404(
            BanquetBooking.objects.select_related('cafe', 'hall'),
            pk=booking_id,
        )
        if not _can_manage_cafe_schedule(request.user, booking.cafe_id):
            return Response(
                {'error': 'Только администратор заведения или суперадмин может отправлять заявки в iikoCloud.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        config = _get_or_create_config(booking.cafe_id)
        raw_table_ids = request.data.get('table_ids')
        if raw_table_ids is not None and not isinstance(raw_table_ids, list):
            return Response(
                {'error': 'Поле table_ids должно быть списком идентификаторов столов.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        terminal_group_id = str(request.data.get('terminal_group_id') or '').strip() or None
        comment = request.data.get('comment')
        if comment is not None:
            comment = str(comment)
        should_remind = bool(request.data.get('should_remind', True))

        try:
            result = push_booking_to_iiko(
                booking=booking,
                config=config,
                table_ids=raw_table_ids,
                terminal_group_id=terminal_group_id,
                comment=comment,
                should_remind=should_remind,
            )
        except IikoApiError as exc:
            logger.warning("iiko push failed for booking=%s cafe=%s: %s", booking.id, booking.cafe_id, exc)
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        serialized_booking = BanquetBookingSerializer(result['booking'], context={'request': request}).data
        return Response({
            'booking': serialized_booking,
            'reserve_id': result['reserve_id'],
            'correlation_id': result['correlation_id'],
            'creation_status': result['creation_status'],
            'iiko_status': result['iiko_status'],
            'message': result['message'],
        }, status=status.HTTP_200_OK)


class IikoBookingCheckStatusView(APIView):
    """
    Проверяет актуальный статус отправленной в iikoCloud заявки (полезно при creationStatus=InProgress).
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, booking_id):
        booking = get_object_or_404(
            BanquetBooking.objects.select_related('cafe', 'hall'),
            pk=booking_id,
        )
        if not _can_manage_cafe_schedule(request.user, booking.cafe_id):
            return Response(
                {'error': 'Нет прав на проверку статуса этой заявки в iikoCloud.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        config = _get_or_create_config(booking.cafe_id)
        try:
            result = check_pushed_booking_status(booking, config)
        except IikoApiError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        serialized_booking = BanquetBookingSerializer(result['booking'], context={'request': request}).data
        return Response({
            'booking': serialized_booking,
            'creation_status': result['creation_status'],
            'iiko_status': result['iiko_status'],
            'error': result.get('error', ''),
            'message': result['message'],
        }, status=status.HTTP_200_OK)


class IikoTerminalStatusView(APIView):
    """
    Проверяет live-статус онлайн/офлайн (/api/1/terminal_groups/is_alive) терминальных групп заведения
    и обновляет terminal_groups_cache. Доступно суперадмину и администратору своего заведения.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, cafe_id):
        if not _can_manage_cafe_schedule(request.user, cafe_id):
            return Response(
                {'error': 'Нет прав на проверку статуса терминалов этого заведения.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        config = _get_or_create_config(cafe_id)
        if not config.is_enabled:
            return Response({'error': 'Интеграция iikoCloud выключена для этого заведения.'}, status=status.HTTP_400_BAD_REQUEST)
        if not config.get_effective_api_login() or not config.iiko_organization_id:
            return Response(
                {'error': 'Не заполнены реквизиты iikoCloud (apiKey и organizationId).'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        client = config.build_client()
        try:
            terminal_groups = list(config.terminal_groups_cache or [])
            if not terminal_groups:
                terminal_groups = client.get_terminal_groups([config.iiko_organization_id])

            tg_ids = [str(tg.get('id') or '').strip() for tg in terminal_groups if str(tg.get('id') or '').strip()]
            alive_map = client.get_terminal_groups_is_alive([config.iiko_organization_id], tg_ids) if tg_ids else {}
            alive_lower = {k.lower(): v for k, v in alive_map.items()}

            updated_groups = []
            for tg in terminal_groups:
                if not isinstance(tg, dict):
                    continue
                item = dict(tg)
                tid = str(item.get('id') or '').strip().lower()
                if tid in alive_lower:
                    item['isAlive'] = alive_lower[tid]
                updated_groups.append(item)

            config.terminal_groups_cache = updated_groups
            config.save(update_fields=['terminal_groups_cache'])

            return Response({
                'terminal_groups': updated_groups,
                'selected_terminal_ids': config.get_effective_terminal_group_ids(),
                'checked_at': timezone.now().isoformat(),
            })
        except IikoApiError as exc:
            logger.warning("iiko terminal-status failed for cafe=%s: %s", cafe_id, exc)
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
