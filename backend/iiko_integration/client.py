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
            body_text = (response.text or '').lower()
            if 'is not allowed for this apilogin' not in body_text:
                logger.info("iikoCloud token expired, refreshing and retrying %s", endpoint)
                self.get_access_token(force_refresh=True)
                return self._post(endpoint, payload, retry_on_unauthorized=False)

        return self._parse_response(response)

    def get_organizations(self, organization_ids: list[str] | None = None) -> list[dict]:
        """
        Получает список организаций с поддержкой банкетов/резервов.
        Сначала обращается к /api/1/reserve/available_organizations (модуль Banquets/Reserves),
        при ошибке или пустом списке — откатывается на общий /api/1/organizations.
        """
        payload: dict = {'returnAdditionalInfo': True}
        if organization_ids:
            payload['organizationIds'] = [oid for oid in organization_ids if oid]

        reserve_succeeded = False
        try:
            data = self._post('/api/1/reserve/available_organizations', payload)
            orgs = data.get('organizations', []) or []
            reserve_succeeded = True
            logger.info(
                "iiko /api/1/reserve/available_organizations returned %d org(s) (keys=%s)",
                len(orgs),
                list(data.keys()),
            )
            if orgs:
                return orgs
        except IikoApiError as exc:
            logger.info(
                "Falling back from /api/1/reserve/available_organizations to /api/1/organizations: %s",
                exc,
            )

        fallback_payload: dict = {'returnAdditionalInfo': True, 'includeDisabled': False}
        if organization_ids:
            fallback_payload['organizationIds'] = [oid for oid in organization_ids if oid]
        try:
            data = self._post('/api/1/organizations', fallback_payload)
            orgs = data.get('organizations', []) or []
            logger.info(
                "iiko /api/1/organizations returned %d org(s) (keys=%s)",
                len(orgs),
                list(data.keys()),
            )
            return orgs
        except IikoApiError as exc:
            if reserve_succeeded:
                logger.info("Fallback /api/1/organizations also unavailable (%s); returning empty list", exc)
                return []
            raise

    @staticmethod
    def _parse_terminal_groups_response(data: dict) -> list[dict]:
        groups: list[dict] = []
        seen_ids: set[str] = set()

        def _append_item(item: dict, fallback_org_id: str | None = None, is_sleeping: bool = False):
            tid = item.get('id')
            if not tid or tid in seen_ids:
                return
            seen_ids.add(tid)
            name = item.get('name', '') or f'Терминал {str(tid)[:8]}'
            if is_sleeping and '(офлайн)' not in name:
                name = f"{name} (офлайн)"
            groups.append({
                'id': tid,
                'organizationId': item.get('organizationId') or fallback_org_id,
                'name': name,
                'address': item.get('address', '') or '',
            })

        for key, is_sleeping in (('terminalGroups', False), ('terminalGroupsInSleep', True)):
            for entry in data.get(key, []) or []:
                if not isinstance(entry, dict):
                    continue
                org_id = entry.get('organizationId')
                if isinstance(entry.get('items'), list):
                    for item in entry.get('items', []):
                        if isinstance(item, dict):
                            _append_item(item, fallback_org_id=org_id, is_sleeping=is_sleeping)
                elif isinstance(entry.get('terminalGroupIds'), list):
                    for tid in entry.get('terminalGroupIds', []):
                        if isinstance(tid, str) and tid:
                            _append_item({'id': tid}, fallback_org_id=org_id, is_sleeping=is_sleeping)
                elif entry.get('id'):
                    _append_item(entry, is_sleeping=is_sleeping)

        return groups

    def get_terminal_groups(self, organization_ids: list[str]) -> list[dict]:
        """
        Получает доступные терминальные группы для банкетов/резервов.
        Сначала вызывает /api/1/reserve/available_terminal_groups (права модуля Reserves),
        при ошибке или пустом списке — автоматически пробует /api/1/terminal_groups.
        """
        if not organization_ids:
            return []

        reserve_succeeded = False
        try:
            data = self._post(
                '/api/1/reserve/available_terminal_groups',
                {'organizationIds': organization_ids},
            )
            groups = self._parse_terminal_groups_response(data)
            reserve_succeeded = True
            logger.info(
                "iiko /api/1/reserve/available_terminal_groups returned %d group(s) for orgs=%s (keys=%s)",
                len(groups),
                organization_ids,
                list(data.keys()),
            )
            if groups:
                return groups
        except IikoApiError as exc:
            logger.info(
                "Falling back from /api/1/reserve/available_terminal_groups to /api/1/terminal_groups: %s",
                exc,
            )

        try:
            data = self._post(
                '/api/1/terminal_groups',
                {'organizationIds': organization_ids, 'includeDisabled': False},
            )
            groups = self._parse_terminal_groups_response(data)
            logger.info(
                "iiko /api/1/terminal_groups returned %d group(s) for orgs=%s (keys=%s)",
                len(groups),
                organization_ids,
                list(data.keys()),
            )
            return groups
        except IikoApiError as exc:
            if reserve_succeeded:
                logger.info("Fallback /api/1/terminal_groups unavailable (%s); returning empty list", exc)
                return []
            raise

    def get_terminal_groups_is_alive(
        self,
        organization_ids: list[str],
        terminal_group_ids: list[str] | None = None,
    ) -> dict[str, bool]:
        """
        Проверяет статус онлайн/офлайн терминальных групп (/api/1/terminal_groups/is_alive).
        Возвращает словарь {terminal_group_id: is_alive_bool}.
        """
        if not organization_ids:
            return {}
        payload: dict = {'organizationIds': [oid for oid in organization_ids if oid]}
        if terminal_group_ids:
            payload['terminalGroupIds'] = [tid for tid in terminal_group_ids if tid]

        data = self._post('/api/1/terminal_groups/is_alive', payload)
        status_map: dict[str, bool] = {}
        for item in data.get('isAliveStatus') or []:
            if not isinstance(item, dict):
                continue
            tid = str(item.get('terminalGroupId') or '').strip()
            if tid:
                status_map[tid] = bool(item.get('isAlive'))

        logger.info(
            "iiko /api/1/terminal_groups/is_alive returned %d status(es): %s",
            len(status_map),
            status_map,
        )
        return status_map

    @staticmethod
    def _extract_section_tables(sec: dict) -> tuple[list[dict], int, int]:
        raw_tables = sec.get('tables') or []
        deleted_count = 0
        tables: list[dict] = []
        seen_ids: set[str] = set()

        for t in raw_tables:
            if not isinstance(t, dict):
                continue
            if t.get('isDeleted'):
                deleted_count += 1
                continue
            tid = t.get('id')
            if not tid or tid in seen_ids:
                continue
            seen_ids.add(tid)
            tables.append({
                'id': tid,
                'posId': t.get('posId') or '',
                'number': t.get('number'),
                'name': t.get('name', '') or '',
                'seatingCapacity': t.get('seatingCapacity'),
            })

        # Fallback: если tables пуст, пробуем извлечь столы из schema.tableElements (при returnSchema=True)
        if not tables:
            schema = sec.get('schema') if isinstance(sec.get('schema'), dict) else {}
            for el in schema.get('tableElements') or []:
                if not isinstance(el, dict):
                    continue
                tid = el.get('tableId') or el.get('id')
                if not tid or tid in seen_ids:
                    continue
                seen_ids.add(tid)
                tables.append({
                    'id': tid,
                    'number': el.get('number'),
                    'name': el.get('name', '') or '',
                    'seatingCapacity': el.get('seatingCapacity'),
                })

        return tables, len(raw_tables), deleted_count

    def get_available_restaurant_sections(self, terminal_group_ids: list[str]) -> list[dict]:
        if not terminal_group_ids:
            return []

        def _fetch(return_schema: bool) -> dict:
            return self._post(
                '/api/1/reserve/available_restaurant_sections',
                {
                    'terminalGroupIds': terminal_group_ids,
                    'returnSchema': return_schema,
                },
            )

        data = _fetch(return_schema=False)
        raw_sections = data.get('restaurantSections', []) or []

        def _parse(sec_list: list) -> tuple[list[dict], list[str]]:
            parsed: list[dict] = []
            diag: list[str] = []
            for sec in sec_list:
                if not isinstance(sec, dict):
                    continue
                tables, raw_cnt, del_cnt = self._extract_section_tables(sec)
                parsed.append({
                    'id': sec.get('id'),
                    'terminalGroupId': sec.get('terminalGroupId'),
                    'name': sec.get('name', ''),
                    'tables': tables,
                })
                schema = sec.get('schema') if isinstance(sec.get('schema'), dict) else None
                schema_info = f" schema_keys={list(schema.keys())}" if schema else ""
                diag.append(
                    f"{sec.get('name', '?')!r}(raw={raw_cnt},active={len(tables)},deleted={del_cnt},keys={list(sec.keys())}{schema_info})"
                )
            return parsed, diag

        sections, diag_items = _parse(raw_sections)
        total_tables = sum(len(s['tables']) for s in sections)

        if sections and total_tables == 0:
            logger.info(
                "iiko /api/1/reserve/available_restaurant_sections returned 0 tables with returnSchema=False (%s); retrying with returnSchema=True",
                ', '.join(diag_items),
            )
            try:
                data_schema = _fetch(return_schema=True)
                raw_sections_schema = data_schema.get('restaurantSections', []) or []
                sections_schema, diag_schema = _parse(raw_sections_schema)
                if sections_schema:
                    sections = sections_schema
                    diag_items = diag_schema
                    total_tables = sum(len(s['tables']) for s in sections)
            except IikoApiError as exc:
                logger.warning(
                    "iiko /api/1/reserve/available_restaurant_sections with returnSchema=True failed (%s); keeping sections from returnSchema=False",
                    exc,
                )

        logger.info(
            "iiko /api/1/reserve/available_restaurant_sections returned %d section(s), %d table(s) for terminal_groups=%s: %s",
            len(sections),
            total_tables,
            terminal_group_ids,
            ', '.join(diag_items) if diag_items else 'none',
        )
        return sections

    def get_sections_workload(self, section_ids: list[str], date_from: str, date_to: str | None = None) -> dict:
        payload: dict = {
            'restaurantSectionIds': section_ids,
            'dateFrom': date_from,
        }
        if date_to:
            payload['dateTo'] = date_to
        return self._post(
            '/api/1/reserve/restaurant_sections_workload',
            payload,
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

    def create_reserve(self, payload: dict) -> dict:
        """
        Создаёт новый резерв/банкет в iikoCloud (/api/1/reserve/create).
        Возвращает dict с correlationId и reserveInfo.
        """
        data = self._post('/api/1/reserve/create', payload)
        logger.info(
            "iiko /api/1/reserve/create response: correlationId=%s reserve_id=%s creationStatus=%s",
            data.get('correlationId'),
            (data.get('reserveInfo') or {}).get('id'),
            (data.get('reserveInfo') or {}).get('creationStatus'),
        )
        return data

    def get_command_status(self, organization_id: str, correlation_id: str) -> dict:
        """
        Проверяет статус асинхронной команды в iikoCloud (/api/1/commands/status).
        """
        return self._post(
            '/api/1/commands/status',
            {
                'organizationId': organization_id,
                'correlationId': correlation_id,
            },
        )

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
