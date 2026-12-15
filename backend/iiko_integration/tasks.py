import logging
from datetime import timedelta
from celery import shared_task
from django.utils import timezone

from .client import IikoApiError
from .models import IikoOrganizationConfig, IikoWebhookEvent
from .services import (
    sync_nomenclature_for_cafe,
    sync_reserve_payload,
    sync_upcoming_reserves_for_cafe,
)

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, retry_backoff=True)
def process_iiko_webhook_task(self, webhook_event_id: int):
    try:
        event = IikoWebhookEvent.objects.select_related('cafe', 'cafe__iiko_config').get(id=webhook_event_id)
    except IikoWebhookEvent.DoesNotExist:
        logger.warning("IikoWebhookEvent %s not found", webhook_event_id)
        return

    config = getattr(event.cafe, 'iiko_config', None)
    if config is None or not config.is_enabled:
        event.status = 'ignored'
        event.error_message = 'Интеграция iikoCloud отключена для данного кафе.'
        event.processed_at = timezone.now()
        event.save(update_fields=['status', 'error_message', 'processed_at'])
        return

    try:
        payload = event.payload or {}
        event_type = str(payload.get('eventType') or event.event_type or '')

        if event_type and event_type not in ('ReserveUpdate', 'ReserveError'):
            event.status = 'ignored'
            event.error_message = f'Тип события {event_type} не обрабатывается модулем банкетов.'
            event.processed_at = timezone.now()
            event.save(update_fields=['status', 'error_message', 'processed_at'])
            return

        if event_type == 'ReserveError':
            err_info = (payload.get('eventInfo') or {}).get('errorInfo') or {}
            msg = err_info.get('message') or err_info.get('description') or 'Ошибка обработки резерва в iikoFront'
            event.status = 'failed'
            event.error_message = str(msg)
            event.processed_at = timezone.now()
            event.save(update_fields=['status', 'error_message', 'processed_at'])
            config.last_error = str(msg)
            config.save(update_fields=['last_error'])
            return

        event_info = payload.get('eventInfo') or payload
        result_status, message, _booking = sync_reserve_payload(config, event_info)
        logger.info(
            "iiko webhook event=%s cafe=%s type=%s -> %s (%s)",
            webhook_event_id,
            config.cafe_id,
            event_type or 'ReserveUpdate',
            result_status,
            message,
        )

        event.status = result_status
        event.error_message = '' if result_status == 'processed' else message
        event.processed_at = timezone.now()
        event.save(update_fields=['status', 'error_message', 'processed_at'])

        config.last_webhook_at = timezone.now()
        config.last_error = ''
        config.save(update_fields=['last_webhook_at', 'last_error'])

    except Exception as exc:
        logger.exception("Error processing IikoWebhookEvent %s", webhook_event_id)
        event.status = 'failed'
        event.error_message = str(exc)
        event.processed_at = timezone.now()
        event.save(update_fields=['status', 'error_message', 'processed_at'])
        config.last_error = str(exc)
        config.save(update_fields=['last_error'])
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2, retry_backoff=True)
def sync_iiko_nomenclature_task(self, cafe_id: int):
    config = IikoOrganizationConfig.objects.select_related('cafe').filter(cafe_id=cafe_id, is_enabled=True).first()
    if not config:
        return 0
    try:
        return sync_nomenclature_for_cafe(config)
    except IikoApiError as exc:
        config.last_error = str(exc)
        config.save(update_fields=['last_error'])
        raise


@shared_task(bind=True, max_retries=2, retry_backoff=True)
def sync_iiko_reserves_task(
    self,
    cafe_id: int,
    days_ahead: int | None = None,
    days_back: int | None = None,
    trigger: str = 'manual',
    date_from: str | None = None,
    date_to: str | None = None,
):
    config = IikoOrganizationConfig.objects.select_related('cafe').filter(cafe_id=cafe_id, is_enabled=True).first()
    if not config:
        return {'status': 'disabled'}

    if date_from and date_to:
        date_from_str = f"{str(date_from).strip()[:10]} 00:00:00.000"
        date_to_str = f"{str(date_to).strip()[:10]} 23:59:59.000"
    else:
        effective_ahead = int(days_ahead if days_ahead is not None else (config.sync_days_ahead or 90))
        effective_back = int(days_back if days_back is not None else (config.sync_days_back or 1))

        now = timezone.localtime(timezone.now())
        date_from_str = (now - timedelta(days=effective_back)).strftime('%Y-%m-%d 00:00:00.000')
        date_to_str = (now + timedelta(days=effective_ahead)).strftime('%Y-%m-%d 23:59:59.000')

    try:
        return sync_upcoming_reserves_for_cafe(config, date_from_str, date_to_str, trigger=trigger)
    except IikoApiError as exc:
        logger.error("Failed to sync iiko reserves for cafe %s: %s", cafe_id, exc)
        raise


@shared_task
def dispatch_scheduled_iiko_syncs():
    """
    Периодическая задача Celery Beat (запускается каждые 15 минут).
    Проверяет расписание (дневное окно + интервал) для каждой организации и запускает выгрузку.
    """
    now = timezone.now()
    configs = IikoOrganizationConfig.objects.select_related('cafe').filter(
        is_enabled=True,
        auto_sync_enabled=True,
    )

    dispatched = []
    for config in configs:
        if config.is_due_for_scheduled_sync(now=now):
            sync_iiko_reserves_task.delay(config.cafe_id, trigger='scheduled')
            dispatched.append(config.cafe_id)
            logger.info("Dispatched scheduled iiko sync for cafe %s (%s)", config.cafe_id, config.cafe.name)

    return {'dispatched_cafe_ids': dispatched}
