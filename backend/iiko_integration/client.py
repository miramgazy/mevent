import hashlib
import logging
import re
import requests
from django.core.cache import cache

logger = logging.getLogger(__name__)


class IikoApiError(Exception):
    def __init__(self, message: str, status_code: int | None = None, payload: dict | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload or {}


class IikoCloudClient:
    """
    Клиент для работы с iikoCloud API (https://api-ru.iiko.services).
    Поддерживает авторизацию v2 (/api/v2/access_token с apiKey + appId + clientSecret)
    и обратную совместимость с v1 (/api/1/access_token с apiLogin), если appId/clientSecret не заданы.
    Кэширует bearer-токен в Redis на 50 минут (TTL токена iiko = 60 минут).
    """

    TOKEN_TTL_SECONDS = 50 * 60

    @staticmethod
    def normalize_base_url(base_url: str | None) -> str:
        cleaned = (base_url or 'https://api-ru.iiko.services').strip().rstrip('/')
        cleaned = re.sub(r'/api(?:/v?\d+)?$', '', cleaned, flags=re.IGNORECASE)
        return cleaned or 'https://api-ru.iiko.services'

    def __init__(
        self,
        api_login: str,
        base_url: str = 'https://api-ru.iiko.services',
        timeout: int = 20,
        app_id: str = '',
        client_secret: str = '',
    ):
        self.api_login = (api_login or '').strip()
        self.base_url = self.normalize_base_url(base_url)
        self.timeout = timeout
        self.app_id = (app_id or '').strip()
        self.client_secret = (client_secret or '').strip()

    @property
    def use_v2_auth(self) -> bool:
        return bool(self.app_id or self.client_secret)

    def _token_cache_key(self) -> str:
        raw = (
            f"{self.base_url}:v2:{self.api_login}:{self.app_id}:{self.client_secret}"
            if self.use_v2_auth
            else f"{self.base_url}:v1:{self.api_login}"
        )
        digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()[:24]
        return f"iiko:access_token:{digest}"

    def get_access_token(self, force_refresh: bool = False) -> str:
        if not self.api_login:
            raise IikoApiError('Не указан API Key (apiLogin) для iikoCloud.')

        if self.use_v2_auth:
            if not self.app_id:
                raise IikoApiError('Не указан iiko App ID (appId) для авторизации v2.')
            if not self.client_secret:
                raise IikoApiError('Не указан iiko Client Secret (clientSecret) для авторизации v2.')

        cache_key = self._token_cache_key()
        if not force_refresh:
            cached = cache.get(cache_key)
            if cached:
                return cached

        if self.use_v2_auth:
            url = f"{self.base_url}/api/v2/access_token"
            payload = {
                'apiKey': self.api_login,
                'appId': self.app_id,
                'clientSecret': self.client_secret,
            }
        else:
            url = f"{self.base_url}/api/1/access_token"
            payload = {'apiLogin': self.api_login}

        try:
            response = requests.post(
                url,
                json=payload,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise IikoApiError(f"Ошибка подключения к iikoCloud: {exc}") from exc

        try:
            data = self._parse_response(response)
        except IikoApiError as exc:
            if not self.use_v2_auth and '/api/v2/access_token' in str(exc):
                raise IikoApiError(
                    'Этот API-ключ требует авторизацию iikoCloud API v2 (/api/v2/access_token). '
                    'Укажите поля iiko App ID (appId) и iiko Client Secret (clientSecret) в настройках этой организации.',
                    exc.status_code,
                    exc.payload,
                ) from exc
            raise

        token = data.get('token') or data.get('accessToken')
        if not token:
            raise IikoApiError('iikoCloud не вернул access token.', response.status_code, data)

        ttl = self.TOKEN_TTL_SECONDS
        expires_in = data.get('expiresIn')
        if isinstance(expires_in, (int, float)) and expires_in > 120:
            ttl = max(60, min(int(expires_in) - 300, self.TOKEN_TTL_SECONDS))

        cache.set(cache_key, token, ttl)
        return token

    def _parse_response(self, response: requests.Response) -> dict:
        try:
            data = response.json() if response.content else {}
        except ValueError:
            data = {'raw': response.text}

        if response.status_code >= 400:
            description = (
                data.get('errorDescription')
                or data.get('error')
                or data.get('message')
                or f"HTTP {response.status_code}"
            )
            raise IikoApiError(description, response.status_code, data)
        return data

    def _post(self, endpoint: str, payload: dict, retry_on_unauthorized: bool = True) -> dict:
        token = self.get_access_token()
        url = f"{self.base_url}{endpoint}"
        headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json',
        }

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=self.timeout)
        except requests.RequestException as exc:
            raise IikoApiError(f"Сетевая ошибка при запросе {endpoint}: {exc}") from exc

        if response.status_code == 401 and retry_on_unauthorized:
            logger.info("iikoCloud token expired, refreshing and retrying %s", endpoint)
            self.get_access_token(force_refresh=True)
            return self._post(endpoint, payload, retry_on_unauthorized=False)

        return self._parse_response(response)

    def get_organizations(self, organization_ids: list[str] | None = None) -> list[dict]:
        payload: dict = {'returnAdditionalInfo': True, 'includeDisabled': False}
        if organization_ids:
            payload['organizationIds'] = [oid for oid in organization_ids if oid]
        data = self._post('/api/1/organizations', payload)
        return data.get('organizations', [])

    def get_terminal_groups(self, organization_ids: list[str]) -> list[dict]:
        data = self._post(
            '/api/1/terminal_groups',
            {'organizationIds': organization_ids, 'includeDisabled': False},
        )
        groups = []
        for org_entry in data.get('terminalGroups', []):
            for item in org_entry.get('items', []):
                groups.append({
                    'id': item.get('id'),
                    'organizationId': item.get('organizationId') or org_entry.get('organizationId'),
                    'name': item.get('name', ''),
                    'address': item.get('address', ''),
                })
        return groups

    def get_available_restaurant_sections(self, terminal_group_ids: list[str]) -> list[dict]:
        if not terminal_group_ids:
            return []
        data = self._post(
            '/api/1/reserve/available_restaurant_sections',
            {
                'terminalGroupIds': terminal_group_ids,
                'returnSchema': False,
            },
        )
        sections = []
        for sec in data.get('restaurantSections', []):
            tables = [
                {
                    'id': t.get('id'),
                    'number': t.get('number'),
                    'name': t.get('name', ''),
                    'seatingCapacity': t.get('seatingCapacity'),
                }
                for t in sec.get('tables', [])
            ]
            sections.append({
                'id': sec.get('id'),
                'terminalGroupId': sec.get('terminalGroupId'),
                'name': sec.get('name', ''),
                'tables': tables,
            })
        return sections

    def get_sections_workload(self, section_ids: list[str], date_from: str, date_to: str) -> dict:
        return self._post(
            '/api/1/reserve/restaurant_sections_workload',
            {
                'restaurantSectionIds': section_ids,
                'dateFrom': date_from,
                'dateTo': date_to,
            },
        )

    def get_reserves_by_ids(self, organization_id: str, reserve_ids: list[str]) -> list[dict]:
        if not reserve_ids:
            return []
        data = self._post(
            '/api/1/reserve/status_by_id',
            {
                'organizationId': organization_id,
                'reserveIds': reserve_ids,
            },
        )
        return data.get('reserves', [])

    def get_nomenclature(self, organization_id: str) -> list[dict]:
        data = self._post('/api/1/nomenclature', {'organizationId': organization_id})
        return data.get('products', [])

    def get_webhook_settings(self, organization_id: str) -> dict:
        return self._post('/api/1/webhooks/settings', {'organizationId': organization_id})

    def update_webhook_settings(self, organization_id: str, webhooks_uri: str, auth_token: str) -> dict:
        payload = {
            'organizationId': organization_id,
            'webHooksUri': webhooks_uri,
            'authToken': auth_token,
            'webHooksFilter': {
                'reserveFilter': {
                    'updates': True,
                    'errors': True,
                },
            },
        }
        return self._post('/api/1/webhooks/update_settings', payload)
