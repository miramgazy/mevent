import logging
import requests
from celery import shared_task
from django.conf import settings

from system_settings.email_utils import send_email_with_active_settings
from system_settings.waba_templates import (
    send_booking_confirmation_via_waba,
    send_password_reset_via_waba,
)

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def send_booking_confirmation_waba_task(self, booking_id: int, confirmation_code: str):
    from .models import BanquetBooking

    booking = BanquetBooking.objects.select_related('cafe', 'hall').filter(pk=booking_id).first()
    if booking is None:
        logger.warning("BanquetBooking %s not found for WABA confirmation", booking_id)
        return
    logger.info("Sending booking confirmation via Meta WABA for booking %s to %s", booking_id, booking.client_phone)
    res = send_booking_confirmation_via_waba(booking, confirmation_code)
    logger.info("Booking confirmation WABA sent for booking %s: %s", booking_id, res)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def send_password_reset_waba_task(self, user_id: int, phone_number: str, confirmation_code: str):
    from .models import User

    user = User.objects.select_related('cafe').filter(pk=user_id).first()
    if user is None:
        logger.warning("User %s not found for WABA password reset", user_id)
        return
    logger.info("Sending password reset code via Meta WABA for user %s to %s", user_id, phone_number)
    res = send_password_reset_via_waba(user, phone_number, confirmation_code)
    logger.info("Password reset WABA sent for user %s: %s", user_id, res)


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
