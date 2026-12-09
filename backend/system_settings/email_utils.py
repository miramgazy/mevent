from django.conf import settings
from django.core.mail import EmailMessage, get_connection
from .models import SystemSettings


def send_email_with_active_settings(subject: str, message: str, recipient_list: list[str]) -> None:
    """
    Отправляет письмо через SMTP-настройки из БД (расшифрованные в памяти),
    если email_enabled=True; иначе использует стандартные настройки Django из .env.
    """
    cfg = SystemSettings.get_solo()

    if cfg.email_enabled and cfg.email_host:
        connection = get_connection(
            backend='django.core.mail.backends.smtp.EmailBackend',
            host=cfg.email_host,
            port=cfg.email_port,
            username=cfg.email_host_user,
            password=cfg.get_email_host_password(),
            use_tls=cfg.email_use_tls,
            use_ssl=cfg.email_use_ssl,
            fail_silently=False,
        )
        from_email = cfg.default_from_email or cfg.email_host_user or settings.DEFAULT_FROM_EMAIL
    else:
        connection = get_connection(fail_silently=False)
        from_email = settings.DEFAULT_FROM_EMAIL

    email = EmailMessage(
        subject=subject,
        body=message,
        from_email=from_email,
        to=recipient_list,
        connection=connection,
    )
    email.send(fail_silently=False)
