import logging
from django.core.mail import EmailMessage, get_connection
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsSuperAdmin
from .models import SystemSettings
from .serializers import SystemSettingsSerializer
from .waba_client import MetaWabaClient, WabaApiError
from .waba_templates import send_waba_test_template

logger = logging.getLogger(__name__)


class SystemSettingsView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def get(self, request):
        cfg = SystemSettings.get_solo()
        return Response(SystemSettingsSerializer(cfg).data)

    def put(self, request):
        cfg = SystemSettings.get_solo()
        serializer = SystemSettingsSerializer(cfg, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


def _resolve_waba_credentials(request, cfg: SystemSettings) -> tuple[str, str, str]:
    token = (request.data.get('waba_access_token') or '').strip()
    if token:
        cfg.set_waba_access_token(token)
    else:
        token = cfg.get_waba_access_token()

    waba_id = (request.data.get('waba_account_id') or cfg.waba_account_id or '').strip()
    api_version = (request.data.get('waba_api_version') or cfg.waba_api_version or 'v22.0').strip()

    if waba_id:
        cfg.waba_account_id = waba_id
    if api_version:
        cfg.waba_api_version = api_version
    return token, waba_id, api_version


class WabaSyncAllView(APIView):
    """
    По WABA ID и Permanent Token выгружает сразу все доступные номера телефонов и шаблоны.
    """

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request):
        cfg = SystemSettings.get_solo()
        token, waba_id, api_version = _resolve_waba_credentials(request, cfg)
        client = MetaWabaClient(access_token=token, api_version=api_version)

        try:
            phones = client.fetch_phone_numbers(waba_id)
            templates = client.fetch_message_templates(waba_id)

            cfg.waba_phones_cache = phones
            cfg.waba_templates_cache = templates
            cfg.waba_last_synced_at = timezone.now()
            cfg.waba_last_error = ''

            if not cfg.waba_selected_phone_id and len(phones) == 1:
                cfg.waba_selected_phone_id = phones[0]['id']
                cfg.waba_selected_phone_display = phones[0]['display_phone_number']

            cfg.save()
            return Response({
                'message': f'Выгружено телефонов: {len(phones)}, шаблонов: {len(templates)}.',
                'phones': phones,
                'templates': templates,
                'settings': SystemSettingsSerializer(cfg).data,
            })
        except WabaApiError as exc:
            cfg.waba_last_error = str(exc)
            cfg.save()
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class WabaFetchPhonesView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request):
        cfg = SystemSettings.get_solo()
        token, waba_id, api_version = _resolve_waba_credentials(request, cfg)
        client = MetaWabaClient(access_token=token, api_version=api_version)

        try:
            phones = client.fetch_phone_numbers(waba_id)
            cfg.waba_phones_cache = phones
            cfg.waba_last_synced_at = timezone.now()
            cfg.waba_last_error = ''
            cfg.save()
            return Response({
                'message': f'Выгружено номеров: {len(phones)}.',
                'phones': phones,
                'settings': SystemSettingsSerializer(cfg).data,
            })
        except WabaApiError as exc:
            cfg.waba_last_error = str(exc)
            cfg.save()
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class WabaFetchTemplatesView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request):
        cfg = SystemSettings.get_solo()
        token, waba_id, api_version = _resolve_waba_credentials(request, cfg)
        client = MetaWabaClient(access_token=token, api_version=api_version)

        try:
            templates = client.fetch_message_templates(waba_id)
            cfg.waba_templates_cache = templates
            cfg.waba_last_synced_at = timezone.now()
            cfg.waba_last_error = ''
            cfg.save()
            return Response({
                'message': f'Выгружено шаблонов: {len(templates)}.',
                'templates': templates,
                'settings': SystemSettingsSerializer(cfg).data,
            })
        except WabaApiError as exc:
            cfg.waba_last_error = str(exc)
            cfg.save()
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class EmailTestSendView(APIView):
    """
    Отправляет тестовое письмо для проверки SMTP-настроек.
    """

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request):
        recipient = (request.data.get('test_email') or request.user.email or '').strip()
        if not recipient:
            return Response({'error': 'Укажите email получателя для тестового письма.'}, status=status.HTTP_400_BAD_REQUEST)

        cfg = SystemSettings.get_solo()
        host = (request.data.get('email_host') or cfg.email_host or '').strip()
        port = int(request.data.get('email_port') or cfg.email_port or 587)
        use_tls = request.data.get('email_use_tls', cfg.email_use_tls)
        use_ssl = request.data.get('email_use_ssl', cfg.email_use_ssl)
        username = (request.data.get('email_host_user') or cfg.email_host_user or '').strip()
        password = (request.data.get('email_host_password') or '').strip() or cfg.get_email_host_password()
        from_email = (request.data.get('default_from_email') or cfg.default_from_email or username).strip()

        if not host:
            return Response({'error': 'Укажите SMTP сервер (Host).'}, status=status.HTTP_400_BAD_REQUEST)
        if use_tls and use_ssl:
            return Response({'error': 'TLS и SSL не могут быть включены одновременно.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            connection = get_connection(
                backend='django.core.mail.backends.smtp.EmailBackend',
                host=host,
                port=port,
                username=username,
                password=password,
                use_tls=bool(use_tls),
                use_ssl=bool(use_ssl),
                timeout=15,
                fail_silently=False,
            )
            email = EmailMessage(
                subject='Тестовое письмо — mEvent',
                body='Поздравляем! Настройки SMTP в системе mEvent работают корректно.',
                from_email=from_email or 'noreply@mevent.kz',
                to=[recipient],
                connection=connection,
            )
            email.send(fail_silently=False)
            return Response({'message': f'Тестовое письмо успешно отправлено на {recipient}.'})
        except Exception as exc:
            logger.error('SMTP test send failed: %s', exc)
            return Response({'error': f'Ошибка отправки SMTP: {exc}'}, status=status.HTTP_400_BAD_REQUEST)


class WabaTestSendView(APIView):
    """
    Отправляет тестовое сообщение по выбранному шаблону Meta WABA с тестовыми значениями плейсхолдеров.
    """

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request):
        cfg = SystemSettings.get_solo()
        slot = str(request.data.get('slot') or 'booking_confirmation').strip()
        to_phone = str(request.data.get('test_phone') or '').strip()
        template_name = request.data.get('template_name')
        language_code = request.data.get('language_code')
        mappings = request.data.get('mappings')
        phone_number_id = request.data.get('phone_number_id')

        try:
            res = send_waba_test_template(
                cfg=cfg,
                slot=slot,
                to_phone=to_phone,
                template_name=template_name,
                language_code=language_code,
                mappings=mappings,
                phone_number_id=phone_number_id,
            )
            msg_id = ((res.get('messages') or [{}])[0]).get('id', '')
            return Response({
                'message': f'Тестовое сообщение WhatsApp успешно отправлено на {to_phone}.',
                'waba_message_id': msg_id,
            })
        except WabaApiError as exc:
            logger.warning('WABA test send failed: %s', exc)
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
