<template>
  <div class="iiko-module-box">
    <div class="iiko-toggle-header">
      <label class="checkbox-label iiko-main-toggle">
        <input
          type="checkbox"
          :checked="modelValue.is_enabled"
          @change="updateField('is_enabled', $event.target.checked)"
        />
        <span>
          <strong>Интеграция iiko Cloud API (Transport)</strong>
        </span>
      </label>
      <span v-if="modelValue.is_enabled" class="iiko-pill active">
        Включён{{ usesV2Display ? ' · API v2' : '' }}
      </span>
      <span v-else class="iiko-pill">Выключен</span>
    </div>

    <div v-if="modelValue.is_enabled" class="iiko-fields">
      <div class="iiko-form-grid">
        <div class="iiko-field">
          <label>iiko API Base URL</label>
          <input
            type="url"
            :value="modelValue.api_base_url"
            @input="updateField('api_base_url', $event.target.value)"
            placeholder="https://api-ru.iiko.services/api/1"
          />
        </div>

        <div class="iiko-field">
          <label>
            <span>iiko API Login (<code>apiKey</code>)</span>
            <span v-if="meta.has_api_login" class="key-saved-badge">
              <i class="fas fa-lock"></i> зашифрован ({{ meta.masked_api_login }})
            </span>
          </label>
          <div class="secret-input-wrap">
            <input
              :type="showApiLogin ? 'text' : 'password'"
              :value="modelValue.api_login"
              @input="updateField('api_login', $event.target.value)"
              :placeholder="meta.has_api_login ? 'Оставьте пустым, чтобы не менять apiKey' : 'Вставьте iiko API Login (apiKey) из iikoWeb'"
              autocomplete="new-password"
            />
            <button type="button" class="eye-btn" @click="showApiLogin = !showApiLogin" tabindex="-1">
              <i :class="showApiLogin ? 'fas fa-eye-slash' : 'fas fa-eye'"></i>
            </button>
          </div>
        </div>

        <div class="iiko-field">
          <label>
            <span>iiko App ID (<code>appId</code>)</span>
            <span v-if="meta.has_app_id" class="key-saved-badge">
              <i class="fas fa-check-circle"></i> задан
            </span>
          </label>
          <div class="secret-input-wrap">
            <input
              :type="showAppId ? 'text' : 'password'"
              :value="modelValue.app_id"
              @input="updateField('app_id', $event.target.value)"
              placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
              autocomplete="off"
            />
            <button type="button" class="eye-btn" @click="showAppId = !showAppId" tabindex="-1">
              <i :class="showAppId ? 'fas fa-eye-slash' : 'fas fa-eye'"></i>
            </button>
          </div>
        </div>

        <div class="iiko-field">
          <label>
            <span>iiko Client Secret (<code>clientSecret</code>)</span>
            <span v-if="meta.has_client_secret" class="key-saved-badge">
              <i class="fas fa-lock"></i> зашифрован ({{ meta.masked_client_secret }})
            </span>
          </label>
          <div class="secret-input-wrap">
            <input
              :type="showClientSecret ? 'text' : 'password'"
              :value="modelValue.client_secret"
              @input="updateField('client_secret', $event.target.value)"
              :placeholder="meta.has_client_secret ? 'Оставьте пустым, чтобы не менять clientSecret' : 'Вставьте clientSecret из портала разработчика iiko'"
              autocomplete="new-password"
            />
            <button type="button" class="eye-btn" @click="showClientSecret = !showClientSecret" tabindex="-1">
              <i :class="showClientSecret ? 'fas fa-eye-slash' : 'fas fa-eye'"></i>
            </button>
          </div>
        </div>

        <div class="iiko-field">
          <label>iiko Organization ID (<code>organizationId</code>)</label>
          <input
            type="text"
            :value="modelValue.iiko_organization_id"
            @input="updateField('iiko_organization_id', $event.target.value)"
            placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
          />
          <small class="iiko-hint">
            Если оставить пустым — список организаций загрузится при проверке подключения.
          </small>
        </div>

        <div class="iiko-field">
          <label>
            <span>Найденные организации в iikoCloud</span>
            <span v-if="loadingOrgResources" class="loading-inline-badge">
              <i class="fas fa-spinner fa-spin"></i> загрузка терминалов...
            </span>
          </label>
          <select
            v-if="discoveredOrgs.length"
            :value="modelValue.iiko_organization_id"
            :disabled="loadingOrgResources"
            @change="onSelectOrganization($event.target.value)"
          >
            <option value="">— Выберите организацию —</option>
            <option v-for="org in discoveredOrgs" :key="org.id" :value="org.id">
              {{ org.name }} ({{ org.id }})
            </option>
          </select>
          <div v-else class="iiko-action-inline">
            <button
              v-if="cafeId"
              type="button"
              class="iiko-btn secondary"
              :disabled="discovering"
              @click="handleDiscover"
            >
              <i :class="discovering ? 'fas fa-spinner fa-spin' : 'fas fa-plug'"></i>
              {{ discovering ? 'Подключение...' : 'Проверить и загрузить из iiko' }}
            </button>
            <p v-else class="iiko-hint">
              <i class="fas fa-info-circle"></i>
              После создания кафе станет доступна загрузка организаций, терминалов и залов.
            </p>
          </div>
        </div>

        <div v-if="cafeId && discoveredOrgs.length" class="iiko-field full-span">
          <div class="iiko-action-row">
            <button
              type="button"
              class="iiko-btn secondary"
              :disabled="discovering || loadingOrgResources"
              @click="handleDiscover"
            >
              <i :class="discovering ? 'fas fa-spinner fa-spin' : 'fas fa-plug'"></i>
              {{ discovering ? 'Подключение...' : 'Обновить список из iiko' }}
            </button>
          </div>
        </div>

        <div v-if="discoverStatus || discoverError" class="iiko-field full-span">
          <div v-if="discoverStatus" :class="['iiko-msg', discoverWarning ? 'warning' : 'success']">
            {{ discoverStatus }}
          </div>
          <div v-if="discoverError" class="iiko-msg error">
            {{ discoverError }}
          </div>
        </div>

        <div v-if="availableTerminals.length" class="iiko-field">
          <div class="field-label-row">
            <label>Доступные терминалы ({{ selectedTerminalIds.length }}/{{ availableTerminals.length }})</label>
            <div class="select-all-links">
              <button
                v-if="cafeId"
                type="button"
                class="mini-link-btn"
                :disabled="checkingTerminals"
                @click="handleCheckTerminalStatus"
              >
                <i :class="checkingTerminals ? 'fas fa-spinner fa-spin' : 'fas fa-heartbeat'"></i>
                {{ checkingTerminals ? 'Проверка...' : 'Статус касс' }}
              </button>
              <span v-if="cafeId">·</span>
              <button type="button" class="mini-link-btn" @click="selectAllTerminals">Выбрать все</button>
              <span>·</span>
              <button type="button" class="mini-link-btn" @click="clearAllTerminals">Снять</button>
            </div>
          </div>
          <div class="sections-list">
            <label v-for="tg in availableTerminals" :key="tg.id" class="checkbox-label section-item">
              <input
                type="checkbox"
                :checked="selectedTerminalIds.includes(tg.id)"
                @change="toggleTerminal(tg.id, $event.target.checked)"
              />
              <span class="item-main-label">
                <strong>{{ tg.name || 'Терминал' }}</strong>
                <span
                  v-if="tg.isAlive === true"
                  class="tg-alive-badge online"
                  title="Главная касса iikoFront в сети (isAlive: true)"
                >
                  <span class="tg-dot"></span>Онлайн
                </span>
                <span
                  v-else-if="tg.isAlive === false"
                  class="tg-alive-badge offline"
                  title="Главная касса iikoFront не в сети (isAlive: false) — банкеты и вебхуки не синхронизируются"
                >
                  <span class="tg-dot"></span>Офлайн
                </span>
                <small v-if="tg.address" class="item-sub-hint"> — {{ tg.address }}</small>
              </span>
            </label>
          </div>
          <div v-if="offlineSelectedTerminals.length" class="tg-offline-warning">
            <i class="fas fa-exclamation-triangle"></i>
            <span>
              Терминал{{ offlineSelectedTerminals.length > 1 ? 'ы' : '' }}
              <strong>{{ offlineSelectedTerminals.map((t) => t.name || t.id).join(', ') }}</strong>
              сейчас <strong>офлайн</strong> в iikoCloud. Пока главная касса iikoFront выключена, выгрузка банкетов, вебхуки и отправка заявок в iiko по этому терминалу работать не будут.
            </span>
          </div>
          <small class="iiko-hint">
            Если ничего не отмечено — используются все доступные терминалы организации.
          </small>
        </div>
        <div v-else class="iiko-field">
          <label>ID терминальной группы (опционально)</label>
          <input
            type="text"
            :value="modelValue.terminal_group_id"
            @input="updateField('terminal_group_id', $event.target.value)"
            placeholder="UUID терминальной группы (загрузится при проверке)"
          />
        </div>

        <div v-if="filteredSections.length" class="iiko-field">
          <div class="field-label-row">
            <label>Доступные залы для импорта ({{ (modelValue.restaurant_section_ids || []).length }}/{{ filteredSections.length }})</label>
            <div class="select-all-links">
              <button type="button" class="mini-link-btn" @click="selectAllSections">Выбрать все</button>
              <span>·</span>
              <button type="button" class="mini-link-btn" @click="clearAllSections">Снять</button>
            </div>
          </div>
          <div class="sections-list">
            <label v-for="sec in filteredSections" :key="sec.id" class="checkbox-label section-item">
              <input
                type="checkbox"
                :checked="(modelValue.restaurant_section_ids || []).includes(sec.id)"
                @change="toggleSection(sec.id, $event.target.checked)"
              />
              <span class="item-main-label">
                <strong>{{ sec.name }}</strong>
                <small class="item-sub-hint">
                  ({{ (sec.tables || []).length }} ст.<template v-if="terminalNameById(sec.terminalGroupId)"> · {{ terminalNameById(sec.terminalGroupId) }}</template>)
                </small>
              </span>
            </label>
          </div>
          <small class="iiko-hint">
            Если ничего не отмечено — выгружаются все залы выбранных терминалов.
          </small>
        </div>
        <div v-else class="iiko-field">
          <label>Доступные залы для импорта</label>
          <div class="empty-list-placeholder">
            {{ loadingOrgResources ? 'Загрузка залов...' : 'Нажмите «Проверить и загрузить из iiko» или выберите организацию' }}
          </div>
        </div>

        <div class="iiko-field">
          <label>Что импортировать из iikoFront</label>
          <select :value="modelValue.import_mode" @change="updateField('import_mode', $event.target.value)">
            <option value="banquets_only">Только банкеты (с предзаказом)</option>
            <option value="reserves_only">Только резервы (без предзаказа)</option>
            <option value="all">Все (резервы и банкеты)</option>
          </select>
        </div>

        <div class="iiko-field">
          <label>Параметры импорта</label>
          <div class="iiko-checkboxes">
            <label class="checkbox-label">
              <input
                type="checkbox"
                :checked="modelValue.import_dishes"
                @change="updateField('import_dishes', $event.target.checked)"
              />
              <span>Импортировать состав блюд (предзаказ)</span>
            </label>
            <label class="checkbox-label">
              <input
                type="checkbox"
                :checked="modelValue.import_prepayments"
                @change="updateField('import_prepayments', $event.target.checked)"
              />
              <span>Импортировать предоплаты</span>
            </label>
            <label class="checkbox-label">
              <input
                type="checkbox"
                :checked="modelValue.allow_edit_imported"
                @change="updateField('allow_edit_imported', $event.target.checked)"
              />
              <span>Разрешить редактирование заявок из iiko в Mevent</span>
            </label>
          </div>
        </div>
      </div>

      <!-- Блок вебхука и синхронизации (для уже сохранённого кафе) -->
      <div v-if="cafeId" class="iiko-webhook-block">
        <label>URL вебхука для iikoCloud</label>
        <div class="webhook-url-row">
          <input type="text" :value="meta.webhook_url" readonly />
          <button type="button" class="iiko-btn small" @click="copyWebhookUrl" title="Скопировать URL">
            <i class="fas fa-copy"></i>
          </button>
        </div>

        <div class="iiko-action-row">
          <button
            type="button"
            class="iiko-btn primary"
            :disabled="registeringWebhook"
            @click="handleRegisterWebhook"
          >
            <i :class="registeringWebhook ? 'fas fa-spinner fa-spin' : 'fas fa-link'"></i>
            {{ registeringWebhook ? 'Регистрация...' : 'Подключить вебхук в iiko' }}
          </button>

          <button
            type="button"
            class="iiko-btn success"
            :disabled="syncing"
            @click="openSyncModal"
          >
            <i :class="syncing ? 'fas fa-spinner fa-spin' : 'fas fa-sync-alt'"></i>
            {{ syncing ? 'Запуск...' : 'Синхронизировать сейчас' }}
          </button>
        </div>

        <div class="iiko-status-meta">
          <span v-if="meta.webhook_registered_at">
            Вебхук подключён: {{ formatDateTime(meta.webhook_registered_at) }}
          </span>
          <span v-if="meta.last_webhook_at">
            Последний вебхук: {{ formatDateTime(meta.last_webhook_at) }}
          </span>
          <span v-if="meta.last_sync_at">
            Последняя синхронизация: {{ formatDateTime(meta.last_sync_at) }}
          </span>
        </div>

        <div class="iiko-events-toggle">
          <button type="button" class="link-btn" @click="toggleEvents">
            <i :class="showEvents ? 'fas fa-chevron-up' : 'fas fa-chevron-down'"></i>
            {{ showEvents ? 'Скрыть журнал вебхуков' : 'Показать журнал вебхуков' }}
          </button>
        </div>

        <div v-if="showEvents" class="events-list">
          <div v-if="loadingEvents" class="iiko-hint">Загрузка событий...</div>
          <div v-else-if="!events.length" class="iiko-hint">События от iikoCloud ещё не поступали.</div>
          <table v-else class="events-table">
            <thead>
              <tr>
                <th>Время</th>
                <th>Событие</th>
                <th>Статус</th>
                <th>Детали</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="ev in events" :key="ev.id">
                <td>{{ formatDateTime(ev.received_at) }}</td>
                <td>{{ ev.event_type || '—' }}</td>
                <td>
                  <span :class="['ev-badge', ev.status]">{{ ev.status }}</span>
                </td>
                <td class="ev-error">{{ ev.error_message || ev.external_reserve_id || '—' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-if="statusMessage" class="iiko-msg success">{{ statusMessage }}</div>
      <div v-if="errorMessage || meta.last_error" class="iiko-msg error">
        {{ errorMessage || meta.last_error }}
      </div>
    </div>

    <IikoManualSyncModal
      :show="showSyncModal"
      :cafe-id="cafeId"
      :cafe-name="modelValue.iiko_organization_name || ''"
      :before-sync="saveConfigBeforeSync"
      @close="showSyncModal = false"
      @synced="onManualSynced"
    />
  </div>
</template>

<script>
import { ref, computed, watch } from 'vue'
import { iikoApi } from './iikoApi'
import IikoManualSyncModal from './IikoManualSyncModal.vue'

export default {
  name: 'IikoConfigSection',
  components: {
    IikoManualSyncModal,
  },
  props: {
    cafeId: {
      type: Number,
      default: null,
    },
    modelValue: {
      type: Object,
      required: true,
    },
  },
  emits: ['update:modelValue', 'config-saved', 'sections-loaded'],
  setup(props, { emit }) {
    const meta = ref({
      has_api_login: false,
      masked_api_login: '',
      has_app_id: false,
      masked_app_id: '',
      has_client_secret: false,
      masked_client_secret: '',
      uses_v2_auth: false,
      webhook_url: '',
      webhook_registered_at: null,
      last_sync_at: null,
      last_webhook_at: null,
      last_error: '',
      terminal_groups_cache: [],
      restaurant_sections_cache: [],
    })

    const showApiLogin = ref(false)
    const showAppId = ref(false)
    const showClientSecret = ref(false)

    const discoveredOrgs = ref([])
    const discoveredTerminals = ref([])
    const discoveredSections = ref([])
    const discovering = ref(false)
    const checkingTerminals = ref(false)
    const loadingOrgResources = ref(false)
    const registeringWebhook = ref(false)
    const syncing = ref(false)
    const showSyncModal = ref(false)
    const discoverStatus = ref('')
    const discoverWarning = ref(false)
    const discoverError = ref('')
    const statusMessage = ref('')
    const errorMessage = ref('')
    const showEvents = ref(false)
    const loadingEvents = ref(false)
    const events = ref([])

    const availableTerminals = computed(() => {
      if (discoveredTerminals.value.length) return discoveredTerminals.value
      return meta.value.terminal_groups_cache || []
    })

    const availableSections = computed(() => {
      if (discoveredSections.value.length) return discoveredSections.value
      return meta.value.restaurant_sections_cache || []
    })

    const selectedTerminalIds = computed(() => {
      const list = props.modelValue.terminal_group_ids || []
      if (list.length) return list
      return props.modelValue.terminal_group_id ? [props.modelValue.terminal_group_id] : []
    })

    const offlineSelectedTerminals = computed(() => {
      const activeList = selectedTerminalIds.value.length
        ? availableTerminals.value.filter((t) => selectedTerminalIds.value.includes(t.id))
        : availableTerminals.value
      return activeList.filter((t) => t.isAlive === false)
    })

    const handleCheckTerminalStatus = async () => {
      if (!props.cafeId || checkingTerminals.value) return
      checkingTerminals.value = true
      errorMessage.value = ''
      try {
        const data = await iikoApi.getTerminalStatus(props.cafeId)
        const groups = data.terminal_groups || []
        discoveredTerminals.value = groups
        meta.value.terminal_groups_cache = groups
        const onlineCount = groups.filter((g) => g.isAlive === true).length
        const offlineCount = groups.filter((g) => g.isAlive === false).length
        statusMessage.value = `Статус касс обновлён: онлайн — ${onlineCount}, офлайн — ${offlineCount}.`
      } catch (err) {
        errorMessage.value = extractApiError(err, 'Не удалось проверить статус касс iikoFront')
      } finally {
        checkingTerminals.value = false
      }
    }

    const filteredSections = computed(() => {
      const all = availableSections.value
      const chosenTgs = selectedTerminalIds.value
      if (!chosenTgs.length) return all
      const matching = all.filter((sec) => !sec.terminalGroupId || chosenTgs.includes(sec.terminalGroupId))
      return matching.length ? matching : all
    })

    const terminalNameById = (tgId) => {
      if (!tgId) return ''
      const found = availableTerminals.value.find((t) => t.id === tgId)
      return found ? found.name : ''
    }

    const usesV2Display = computed(() => {
      return Boolean(
        meta.value.uses_v2_auth ||
        (props.modelValue.app_id && (props.modelValue.client_secret || meta.value.has_client_secret))
      )
    })

    const updateField = (key, value) => {
      emit('update:modelValue', {
        ...props.modelValue,
        [key]: value,
      })
    }

    const onSelectOrganization = async (orgId) => {
      const org = discoveredOrgs.value.find((o) => o.id === orgId)
      const nextModel = {
        ...props.modelValue,
        iiko_organization_id: orgId,
        iiko_organization_name: org ? org.name : '',
        terminal_group_id: '',
        terminal_group_ids: [],
        restaurant_section_ids: [],
      }
      emit('update:modelValue', nextModel)

      if (!orgId || !props.cafeId) {
        discoveredTerminals.value = []
        discoveredSections.value = []
        meta.value.terminal_groups_cache = []
        meta.value.restaurant_sections_cache = []
        return
      }

      loadingOrgResources.value = true
      discoverStatus.value = ''
      discoverWarning.value = false
      discoverError.value = ''
      statusMessage.value = ''
      errorMessage.value = ''
      try {
        const data = await iikoApi.discover(props.cafeId, {
          api_login: nextModel.api_login,
          api_base_url: nextModel.api_base_url,
          app_id: nextModel.app_id,
          client_secret: nextModel.client_secret,
          iiko_organization_id: orgId,
        })
        if (data.organizations?.length) {
          discoveredOrgs.value = data.organizations
        }
        discoveredTerminals.value = data.terminal_groups || []
        discoveredSections.value = data.restaurant_sections || []
        meta.value.terminal_groups_cache = discoveredTerminals.value
        meta.value.restaurant_sections_cache = discoveredSections.value
        meta.value.last_error = ''
        emit('sections-loaded', discoveredSections.value)

        if (discoveredTerminals.value.length === 1) {
          const singleTgId = discoveredTerminals.value[0].id
          emit('update:modelValue', {
            ...nextModel,
            terminal_group_id: singleTgId,
            terminal_group_ids: [singleTgId],
          })
        }
        const emptyHint = (!discoveredTerminals.value.length || !discoveredSections.value.length)
          ? ' Проверьте, что для этой организации в iikoCloud активирован модуль «Банкеты и резервы» и настроена схема залов.'
          : ''
        discoverWarning.value = Boolean(emptyHint)
        discoverStatus.value = `Загружено для «${org?.name || orgId}»: терминалов — ${discoveredTerminals.value.length}, залов — ${discoveredSections.value.length}.${emptyHint}`
      } catch (err) {
        discoverError.value = err.response?.data?.error || err.response?.data?.detail || err.message || 'Не удалось загрузить терминалы и залы для выбранной организации'
      } finally {
        loadingOrgResources.value = false
      }
    }

    const toggleTerminal = (tgId, checked) => {
      const current = new Set(selectedTerminalIds.value)
      if (checked) {
        current.add(tgId)
      } else {
        current.delete(tgId)
      }
      const next = Array.from(current)
      emit('update:modelValue', {
        ...props.modelValue,
        terminal_group_ids: next,
        terminal_group_id: next[0] || '',
      })
    }

    const selectAllTerminals = () => {
      const next = availableTerminals.value.map((t) => t.id).filter(Boolean)
      emit('update:modelValue', {
        ...props.modelValue,
        terminal_group_ids: next,
        terminal_group_id: next[0] || '',
      })
    }

    const clearAllTerminals = () => {
      emit('update:modelValue', {
        ...props.modelValue,
        terminal_group_ids: [],
        terminal_group_id: '',
      })
    }

    const toggleSection = (sectionId, checked) => {
      const current = new Set(props.modelValue.restaurant_section_ids || [])
      if (checked) {
        current.add(sectionId)
      } else {
        current.delete(sectionId)
      }
      updateField('restaurant_section_ids', Array.from(current))
    }

    const selectAllSections = () => {
      const next = filteredSections.value.map((s) => s.id).filter(Boolean)
      updateField('restaurant_section_ids', next)
    }

    const clearAllSections = () => {
      updateField('restaurant_section_ids', [])
    }

    const loadConfig = async (cafeId) => {
      discoverStatus.value = ''
      discoverWarning.value = false
      discoverError.value = ''
      statusMessage.value = ''
      errorMessage.value = ''
      discoveredOrgs.value = []
      discoveredTerminals.value = []
      discoveredSections.value = []
      showEvents.value = false
      events.value = []

      if (!cafeId) {
        meta.value = {
          has_api_login: false,
          masked_api_login: '',
          has_app_id: false,
          masked_app_id: '',
          has_client_secret: false,
          masked_client_secret: '',
          uses_v2_auth: false,
          webhook_url: '',
          webhook_registered_at: null,
          last_sync_at: null,
          last_webhook_at: null,
          last_error: '',
          terminal_groups_cache: [],
          restaurant_sections_cache: [],
        }
        return
      }

      try {
        const data = await iikoApi.getConfig(cafeId)
        meta.value = {
          has_api_login: Boolean(data.has_api_login),
          masked_api_login: data.masked_api_login || '',
          has_app_id: Boolean(data.has_app_id),
          masked_app_id: data.masked_app_id || '',
          has_client_secret: Boolean(data.has_client_secret),
          masked_client_secret: data.masked_client_secret || '',
          uses_v2_auth: Boolean(data.uses_v2_auth),
          webhook_url: data.webhook_url || '',
          webhook_registered_at: data.webhook_registered_at,
          last_sync_at: data.last_sync_at,
          last_webhook_at: data.last_webhook_at,
          last_error: data.last_error || '',
          terminal_groups_cache: data.terminal_groups_cache || [],
          restaurant_sections_cache: data.restaurant_sections_cache || [],
        }
        const savedTgIds = (data.terminal_group_ids && data.terminal_group_ids.length)
          ? data.terminal_group_ids
          : (data.terminal_group_id ? [data.terminal_group_id] : [])
        emit('update:modelValue', {
          is_enabled: Boolean(data.is_enabled),
          api_base_url: data.api_base_url || 'https://api-ru.iiko.services/api/1',
          api_login: '',
          app_id: data.app_id || '',
          client_secret: '',
          iiko_organization_id: data.iiko_organization_id || '',
          iiko_organization_name: data.iiko_organization_name || '',
          terminal_group_id: data.terminal_group_id || savedTgIds[0] || '',
          terminal_group_ids: savedTgIds,
          restaurant_section_ids: data.restaurant_section_ids || [],
          import_mode: data.import_mode || 'banquets_only',
          import_dishes: data.import_dishes !== undefined ? data.import_dishes : true,
          import_prepayments: data.import_prepayments !== undefined ? data.import_prepayments : true,
          allow_edit_imported: Boolean(data.allow_edit_imported),
        })
      } catch (err) {
        errorMessage.value = err.response?.data?.error || 'Не удалось загрузить настройки iikoCloud'
      }
    }

    watch(
      () => props.cafeId,
      (newId) => {
        loadConfig(newId)
      },
      { immediate: true }
    )

    const handleDiscover = async () => {
      if (!props.cafeId) return
      discovering.value = true
      discoverStatus.value = ''
      discoverWarning.value = false
      discoverError.value = ''
      statusMessage.value = ''
      errorMessage.value = ''
      try {
        const data = await iikoApi.discover(props.cafeId, {
          api_login: props.modelValue.api_login,
          api_base_url: props.modelValue.api_base_url,
          app_id: props.modelValue.app_id,
          client_secret: props.modelValue.client_secret,
          iiko_organization_id: props.modelValue.iiko_organization_id,
        })
        discoveredOrgs.value = data.organizations || []
        discoveredTerminals.value = data.terminal_groups || []
        discoveredSections.value = data.restaurant_sections || []
        meta.value.terminal_groups_cache = discoveredTerminals.value
        meta.value.restaurant_sections_cache = discoveredSections.value
        meta.value.last_error = ''
        emit('sections-loaded', discoveredSections.value)

        if (!props.modelValue.iiko_organization_id && discoveredOrgs.value.length === 1) {
          const singleOrg = discoveredOrgs.value[0]
          emit('update:modelValue', {
            ...props.modelValue,
            iiko_organization_id: singleOrg.id,
            iiko_organization_name: singleOrg.name || '',
            terminal_group_id: discoveredTerminals.value.length === 1 ? discoveredTerminals.value[0].id : props.modelValue.terminal_group_id,
            terminal_group_ids: discoveredTerminals.value.length === 1 ? [discoveredTerminals.value[0].id] : (props.modelValue.terminal_group_ids || []),
          })
        } else {
          if (props.modelValue.iiko_organization_id) {
            const matchedOrg = discoveredOrgs.value.find((o) => o.id === props.modelValue.iiko_organization_id)
            if (matchedOrg && matchedOrg.name) {
              updateField('iiko_organization_name', matchedOrg.name)
            }
          }
          if (!selectedTerminalIds.value.length && discoveredTerminals.value.length === 1) {
            selectAllTerminals()
          }
        }
        const emptyHint = (!discoveredOrgs.value.length || !discoveredTerminals.value.length || !discoveredSections.value.length)
          ? ' Проверьте, что в iikoCloud для этого ApiLogin активирован модуль «Банкеты и резервы» и настроена схема залов.'
          : ''
        discoverWarning.value = Boolean(emptyHint)
        discoverStatus.value = `Подключение успешно: найдено организаций — ${discoveredOrgs.value.length}, терминалов — ${discoveredTerminals.value.length}, залов — ${discoveredSections.value.length}.${emptyHint}`
      } catch (err) {
        discoverError.value = err.response?.data?.error || err.response?.data?.detail || err.message || 'Ошибка подключения к iikoCloud'
      } finally {
        discovering.value = false
      }
    }

    const extractApiError = (err, fallback) => {
      const data = err?.response?.data
      if (typeof data === 'string' && data.trim()) return data
      if (data && typeof data === 'object') {
        if (data.error) return data.error
        if (data.detail) return data.detail
        const firstVal = Object.values(data).flat()[0]
        if (firstVal) return String(firstVal)
      }
      return err?.message || fallback
    }

    const handleRegisterWebhook = async () => {
      if (!props.cafeId) return
      registeringWebhook.value = true
      statusMessage.value = ''
      errorMessage.value = ''
      try {
        await iikoApi.saveConfig(props.cafeId, props.modelValue)
        const res = await iikoApi.registerWebhook(props.cafeId)
        if (res.config) {
          meta.value.webhook_registered_at = res.config.webhook_registered_at
          meta.value.has_api_login = res.config.has_api_login
          meta.value.masked_api_login = res.config.masked_api_login
          meta.value.has_client_secret = res.config.has_client_secret
          meta.value.masked_client_secret = res.config.masked_client_secret
          meta.value.uses_v2_auth = res.config.uses_v2_auth
          meta.value.last_error = ''
        }
        statusMessage.value = res.message || 'Вебхук зарегистрирован в iikoCloud.'
        emit('config-saved')
      } catch (err) {
        errorMessage.value = extractApiError(err, 'Не удалось зарегистрировать вебхук')
      } finally {
        registeringWebhook.value = false
      }
    }

    const openSyncModal = () => {
      if (!props.cafeId) return
      statusMessage.value = ''
      errorMessage.value = ''
      showSyncModal.value = true
    }

    const saveConfigBeforeSync = async () => {
      if (!props.cafeId) return
      await iikoApi.saveConfig(props.cafeId, props.modelValue)
    }

    const onManualSynced = (res) => {
      statusMessage.value = res?.message || 'Синхронизация запущена в фоне.'
      emit('config-saved')
    }

    const copyWebhookUrl = async () => {
      if (!meta.value.webhook_url) return
      try {
        await navigator.clipboard.writeText(meta.value.webhook_url)
        statusMessage.value = 'URL вебхука скопирован в буфер обмена.'
      } catch {
        errorMessage.value = 'Не удалось скопировать URL.'
      }
    }

    const toggleEvents = async () => {
      showEvents.value = !showEvents.value
      if (showEvents.value && props.cafeId) {
        loadingEvents.value = true
        try {
          events.value = await iikoApi.getEvents(props.cafeId)
        } catch {
          events.value = []
        } finally {
          loadingEvents.value = false
        }
      }
    }

    const formatDateTime = (dt) => {
      if (!dt) return ''
      return new Date(dt).toLocaleString('ru-RU', {
        day: '2-digit',
        month: '2-digit',
        year: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      })
    }

    return {
      meta,
      showApiLogin,
      showAppId,
      showClientSecret,
      discoveredOrgs,
      discoveredTerminals,
      availableTerminals,
      availableSections,
      selectedTerminalIds,
      offlineSelectedTerminals,
      filteredSections,
      terminalNameById,
      usesV2Display,
      discovering,
      checkingTerminals,
      loadingOrgResources,
      registeringWebhook,
      syncing,
      showSyncModal,
      discoverStatus,
      discoverWarning,
      discoverError,
      statusMessage,
      errorMessage,
      showEvents,
      loadingEvents,
      events,
      updateField,
      onSelectOrganization,
      toggleTerminal,
      selectAllTerminals,
      clearAllTerminals,
      toggleSection,
      selectAllSections,
      clearAllSections,
      handleDiscover,
      handleCheckTerminalStatus,
      handleRegisterWebhook,
      openSyncModal,
      saveConfigBeforeSync,
      onManualSynced,
      copyWebhookUrl,
      toggleEvents,
      formatDateTime,
    }
  },
}
</script>

<style scoped>
.iiko-module-box {
  border: 1px solid var(--border-color, #d9e2ec);
  border-radius: 10px;
  padding: 1.1rem;
  background: var(--bg-surface-2, #f8fafc);
}

.iiko-toggle-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.iiko-main-toggle {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  cursor: pointer;
  color: var(--text-primary, #1e293b);
}

.iiko-main-toggle input[type='checkbox'] {
  width: 1.15rem;
  height: 1.15rem;
  accent-color: var(--accent, #4f46e5);
}

.iiko-pill {
  font-size: 0.75rem;
  font-weight: 600;
  padding: 0.22rem 0.65rem;
  border-radius: 999px;
  background: var(--bg-surface, #e2e8f0);
  color: var(--text-muted, #475569);
  border: 1px solid var(--border-color, transparent);
}

.iiko-pill.active {
  background: var(--success-soft, #dcfce7);
  color: var(--success-text, #166534);
  border-color: transparent;
}

.iiko-fields {
  margin-top: 1rem;
  padding-top: 1rem;
  border-top: 1px solid var(--border-color, #e2e8f0);
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.iiko-form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem 1.25rem;
  align-items: start;
}

.iiko-field.full-span {
  grid-column: 1 / -1;
}

.iiko-action-inline {
  display: flex;
  align-items: center;
  min-height: 42px;
}

.loading-inline-badge {
  font-size: 0.76rem;
  color: var(--accent-text, #4f46e5);
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.empty-list-placeholder {
  padding: 0.75rem 0.85rem;
  border: 1px dashed var(--border-color, #cbd5e1);
  border-radius: 8px;
  background: var(--bg-surface, #fff);
  color: var(--text-muted, #64748b);
  font-size: 0.84rem;
}

@media (max-width: 768px) {
  .iiko-form-grid {
    grid-template-columns: 1fr;
  }
}

.iiko-field {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.iiko-field label {
  font-size: 0.86rem;
  font-weight: 500;
  color: var(--text-secondary, #334155);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.iiko-field input,
.iiko-field select {
  width: 100%;
  box-sizing: border-box;
  padding: 0.68rem 0.8rem;
  border: 1px solid var(--border-strong, var(--border-color, #cbd5e1));
  border-radius: 8px;
  font-size: 0.92rem;
  background: var(--bg-input, var(--bg-surface, #fff));
  color: var(--text-primary, #1e293b);
}

.iiko-field input:focus,
.iiko-field select:focus {
  outline: none;
  border-color: var(--accent, #4f46e5);
}

.secret-input-wrap {
  position: relative;
  display: flex;
  align-items: center;
}

.secret-input-wrap input {
  padding-right: 2.6rem;
}

.eye-btn {
  position: absolute;
  right: 0.5rem;
  background: transparent;
  border: none;
  color: var(--text-muted, #64748b);
  cursor: pointer;
  padding: 0.35rem 0.45rem;
  border-radius: 6px;
}

.eye-btn:hover {
  color: var(--text-primary, #1e293b);
  background: var(--bg-hover, rgba(0, 0, 0, 0.05));
}

.key-saved-badge {
  font-size: 0.76rem;
  color: var(--success-text, #16a34a);
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
}

.iiko-checkboxes {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 0.5rem 0;
}

.iiko-checkboxes .checkbox-label {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  font-size: 0.88rem;
  color: var(--text-primary, #334155);
  cursor: pointer;
}

.iiko-checkboxes input[type='checkbox'] {
  width: 1.05rem;
  height: 1.05rem;
  accent-color: var(--accent, #4f46e5);
}

.sections-list {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  max-height: 160px;
  overflow-y: auto;
  padding: 0.6rem;
  background: var(--bg-surface, #fff);
  border: 1px solid var(--border-color, #cbd5e1);
  border-radius: 8px;
}

.section-item {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.88rem;
  color: var(--text-primary, #1e293b);
  cursor: pointer;
}

.section-item input[type='checkbox'] {
  width: 1.05rem;
  height: 1.05rem;
  accent-color: var(--accent, #4f46e5);
  flex-shrink: 0;
}

.field-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.select-all-links {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.78rem;
  color: var(--text-muted, #64748b);
}

.mini-link-btn {
  background: none;
  border: none;
  padding: 0;
  color: var(--accent-text, #2563eb);
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}

.mini-link-btn:hover {
  text-decoration: underline;
}

.item-main-label {
  line-height: 1.3;
}

.item-sub-hint {
  color: var(--text-muted, #64748b);
  font-weight: 400;
}

.iiko-action-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
}

.iiko-btn {
  border: none;
  border-radius: 8px;
  padding: 0.58rem 0.95rem;
  font-size: 0.86rem;
  font-weight: 600;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  color: #fff;
  transition: filter 0.15s ease;
}

.iiko-btn:hover:not(:disabled) {
  filter: brightness(1.08);
}

.iiko-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.iiko-btn.primary {
  background: #2563eb;
}

.iiko-btn.secondary {
  background: #475569;
}

.iiko-btn.success {
  background: #16a34a;
}

.iiko-btn.small {
  background: #334155;
  padding: 0.58rem 0.8rem;
}

.iiko-webhook-block {
  margin-top: 0.25rem;
  padding-top: 0.85rem;
  border-top: 1px dashed var(--border-strong, var(--border-color, #cbd5e1));
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}

.iiko-webhook-block > label {
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--text-secondary, #334155);
}

.webhook-url-row {
  display: flex;
  gap: 0.45rem;
}

.webhook-url-row input {
  flex: 1;
  font-family: monospace;
  font-size: 0.82rem;
  padding: 0.55rem 0.7rem;
  border: 1px solid var(--border-color, #cbd5e1);
  border-radius: 8px;
  background: var(--bg-surface, #f1f5f9);
  color: var(--text-secondary, #334155);
}

.iiko-status-meta {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  font-size: 0.8rem;
  color: var(--text-muted, #64748b);
}

.iiko-hint {
  margin: 0;
  font-size: 0.8rem;
  color: var(--text-muted, #64748b);
}

.iiko-msg {
  font-size: 0.85rem;
  padding: 0.65rem 0.85rem;
  border-radius: 8px;
}

.iiko-msg.success {
  background: var(--success-soft, #dcfce7);
  color: var(--success-text, #166534);
}

.iiko-msg.warning {
  background: var(--warning-soft, #fef3c7);
  color: var(--warning-text, #92400e);
}

.iiko-msg.error {
  background: var(--danger-soft, #fee2e2);
  color: var(--danger-text, #991b1b);
}

.link-btn {
  background: none;
  border: none;
  color: var(--accent-text, #2563eb);
  cursor: pointer;
  padding: 0;
  font-size: 0.84rem;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.events-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.78rem;
  background: var(--bg-surface, #fff);
  color: var(--text-primary, #1e293b);
}

.events-table th,
.events-table td {
  border: 1px solid var(--border-color, #e2e8f0);
  padding: 0.4rem 0.5rem;
  text-align: left;
}

.ev-badge {
  padding: 0.14rem 0.45rem;
  border-radius: 4px;
  font-weight: 600;
  font-size: 0.72rem;
}

.ev-badge.processed {
  background: var(--success-soft, #dcfce7);
  color: var(--success-text, #166534);
}

.ev-badge.ignored {
  background: var(--bg-surface-2, #f1f5f9);
  color: var(--text-muted, #475569);
}

.ev-badge.failed {
  background: var(--danger-soft, #fee2e2);
  color: var(--danger-text, #991b1b);
}

.ev-badge.queued {
  background: #fef9c3;
  color: #854d0e;
}

.ev-error {
  max-width: 180px;
  word-break: break-word;
}

.tg-alive-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  margin-left: 0.45rem;
  padding: 0.1rem 0.48rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 700;
  vertical-align: middle;
}

.tg-alive-badge .tg-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.tg-alive-badge.online {
  background: var(--success-soft, rgba(16, 185, 129, 0.15));
  color: var(--success, #059669);
}

.tg-alive-badge.offline {
  background: var(--danger-soft, rgba(239, 68, 68, 0.15));
  color: var(--danger, #dc2626);
}

.tg-offline-warning {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  margin-top: 0.45rem;
  padding: 0.65rem 0.8rem;
  border-radius: 10px;
  background: var(--danger-soft, rgba(239, 68, 68, 0.1));
  border: 1px solid rgba(239, 68, 68, 0.28);
  color: var(--danger, #dc2626);
  font-size: 0.8rem;
  line-height: 1.4;
}
</style>
