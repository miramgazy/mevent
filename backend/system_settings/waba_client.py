import requests


class WabaApiError(Exception):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class MetaWabaClient:
    """
    Клиент Meta WhatsApp Business Cloud API (Graph API).
    Выгружает доступные номера телефонов и шаблоны сообщений по WABA ID.
    """

    BASE_URL = 'https://graph.facebook.com'

    def __init__(self, access_token: str, api_version: str = 'v22.0', timeout: int = 20):
        self.access_token = (access_token or '').strip()
        self.api_version = (api_version or 'v22.0').strip().lstrip('/')
        self.timeout = timeout

    def _headers(self) -> dict:
        if not self.access_token:
            raise WabaApiError('Не указан Meta Access Token (System User Permanent Token).')
        return {
            'Authorization': f'Bearer {self.access_token}',
            'Accept': 'application/json',
            'Content-Type': 'application/json',
        }

    def _handle_response(self, response: requests.Response) -> dict:
        try:
            data = response.json() if response.content else {}
        except ValueError:
            data = {'raw': response.text}

        if response.status_code >= 400 or 'error' in data:
            err = data.get('error') if isinstance(data.get('error'), dict) else {}
            msg = err.get('message') or f'Meta API HTTP {response.status_code}'
            code = err.get('code')
            details = ((err.get('error_data') or {}).get('details') or '').strip() if isinstance(err.get('error_data'), dict) else ''
            if details and details not in msg:
                msg = f'{msg}: {details}'
            if code:
                msg = f'{msg} (code {code})'
            raise WabaApiError(msg, response.status_code)

        return data

    def _get(self, url: str, params: dict | None = None) -> dict:
        try:
            response = requests.get(url, headers=self._headers(), params=params, timeout=self.timeout)
        except requests.RequestException as exc:
            raise WabaApiError(f'Ошибка сети при обращении к Meta Graph API: {exc}') from exc
        return self._handle_response(response)

    def _post(self, url: str, payload: dict) -> dict:
        try:
            response = requests.post(url, headers=self._headers(), json=payload, timeout=self.timeout)
        except requests.RequestException as exc:
            raise WabaApiError(f'Ошибка сети при отправке в Meta Graph API: {exc}') from exc
        return self._handle_response(response)

    def fetch_phone_numbers(self, waba_id: str) -> list[dict]:
        waba_id = (waba_id or '').strip()
        if not waba_id:
            raise WabaApiError('Укажите WhatsApp Business Account ID (WABA ID).')

        url = f'{self.BASE_URL}/{self.api_version}/{waba_id}/phone_numbers'
        params = {
            'fields': 'id,display_phone_number,verified_name,quality_rating,status,code_verification_status',
            'limit': 100,
        }

        phones: list[dict] = []
        next_url: str | None = url
        next_params: dict | None = params

        while next_url:
            data = self._get(next_url, next_params)
            for item in data.get('data', []):
                phones.append({
                    'id': str(item.get('id') or ''),
                    'display_phone_number': item.get('display_phone_number', ''),
                    'verified_name': item.get('verified_name', ''),
                    'quality_rating': item.get('quality_rating', ''),
                    'status': item.get('status', ''),
                    'code_verification_status': item.get('code_verification_status', ''),
                })
            next_url = (data.get('paging') or {}).get('next')
            next_params = None

        return phones

    def fetch_message_templates(self, waba_id: str) -> list[dict]:
        waba_id = (waba_id or '').strip()
        if not waba_id:
            raise WabaApiError('Укажите WhatsApp Business Account ID (WABA ID).')

        url = f'{self.BASE_URL}/{self.api_version}/{waba_id}/message_templates'
        params = {
            'fields': 'id,name,status,category,language,components',
            'limit': 100,
        }

        templates: list[dict] = []
        next_url: str | None = url
        next_params: dict | None = params

        while next_url:
            data = self._get(next_url, next_params)
            for item in data.get('data', []):
                body_text = ''
                header_text = ''
                for comp in item.get('components') or []:
                    comp_type = (comp.get('type') or '').upper()
                    if comp_type == 'BODY':
                        body_text = comp.get('text', '')
                    elif comp_type == 'HEADER' and (comp.get('format') or '').upper() == 'TEXT':
                        header_text = comp.get('text', '')

                templates.append({
                    'id': str(item.get('id') or ''),
                    'name': item.get('name', ''),
                    'status': item.get('status', ''),
                    'category': item.get('category', ''),
                    'language': item.get('language', ''),
                    'header_text': header_text,
                    'body_text': body_text,
                    'components': item.get('components') or [],
                })
            next_url = (data.get('paging') or {}).get('next')
            next_params = None

        return templates

    def send_template_message(
        self,
        phone_number_id: str,
        to_phone: str,
        template_name: str,
        language_code: str,
        components: list[dict] | None = None,
    ) -> dict:
        phone_number_id = (phone_number_id or '').strip()
        if not phone_number_id:
            raise WabaApiError('Не выбран номер телефона отправителя (Phone Number ID) в настройках WABA.')
        if not template_name:
            raise WabaApiError('Не выбран шаблон сообщения Meta WABA.')

        url = f'{self.BASE_URL}/{self.api_version}/{phone_number_id}/messages'
        template_obj: dict = {
            'name': template_name.strip(),
            'language': {'code': (language_code or 'ru').strip()},
        }
        if components:
            template_obj['components'] = components

        payload = {
            'messaging_product': 'whatsapp',
            'recipient_type': 'individual',
            'to': to_phone,
            'type': 'template',
            'template': template_obj,
        }
        return self._post(url, payload)
