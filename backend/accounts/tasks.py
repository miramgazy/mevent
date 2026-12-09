import logging
import requests
from celery import shared_task
from django.conf import settings

from system_settings.email_utils import send_email_with_active_settings

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def send_booking_confirmation_email_task(self, subject: str, message: str, recipient_email: str):
    logger.info("Sending booking confirmation email to %s", recipient_email)
    send_email_with_active_settings(
        subject=subject,
        message=message,
        recipient_list=[recipient_email],
    )
    logger.info("Booking confirmation email sent to %s", recipient_email)


@shared_task(
    bind=True,
    autoretry_for=(requests.RequestException,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def send_booking_confirmation_sms_task(self, payload: dict):
    webhook_url = settings.SMS_WEBHOOK_URL
    if not webhook_url:
        logger.warning("SMS_WEBHOOK_URL is not configured; skipping SMS for booking %s", payload.get('booking_id'))
        return

    logger.info("Sending SMS webhook for booking %s to %s", payload.get('booking_id'), payload.get('phone'))
    response = requests.post(webhook_url, json=payload, timeout=10)
    response.raise_for_status()
    logger.info("SMS webhook succeeded for booking %s", payload.get('booking_id'))


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def send_password_reset_email_task(self, recipient_email: str, confirmation_code: str):
    email_subject = 'Код подтверждения для смены пароля'
    email_message = (
        "Вы получили это письмо от системы бронирования mevent.kz.\n"
        "Если это не Вы, просто игнорируйте это сообщение.\n\n"
        f"Ваш код для замены пароля - {confirmation_code}"
    )

    logger.info("Sending password reset email to %s", recipient_email)
    send_email_with_active_settings(
        subject=email_subject,
        message=email_message,
        recipient_list=[recipient_email],
    )
    logger.info("Password reset email sent to %s", recipient_email)
