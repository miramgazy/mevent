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
          <strong>Интеграция с iikoCloud (iikoWeb)</strong>
        </span>
      </label>
      <span v-if="modelValue.is_enabled" class="iiko-pill active">Включён</span>
      <span v-else class="iiko-pill">Выключен</span>
    </div>

    <div v-if="modelValue.is_enabled" class="iiko-fields">
      <div class="iiko-field">
        <label>URL кластера iikoCloud API</label>
        <input
          type="url"
          :value="modelValue.api_base_url"
          @input="updateField('api_base_url', $event.target.value)"
          placeholder="https://api-ru.iiko.services"
        />
      </div>

      <div class="iiko-field">
        <label>
          API Login (ключ iikoCloud)
          <span v-if="meta.has_api_login" class="key-saved-badge">
            <i class="fas fa-check-circle"></i> сохранён ({{ meta.masked_api_login }})
          </span>
        </label>
        <input
          type="password"
          :value="modelValue.api_login"
          @input="updateField('api_login', $event.target.value)"
          :placeholder="meta.has_api_login ? 'Оставьте пустым, чтобы не менять ключ' : 'Вставьте apiLogin из iikoWeb'"
          autocomplete="new-password"
        />
      </div>

      <div v-if="cafeId" class="iiko-action-row">
        <button
          type="button"
          class="iiko-btn secondary"
          :disabled="discovering"
          @click="handleDiscover"
        >
          <i :class="discovering ? 'fas fa-spinner fa-spin' : 'fas fa-plug'"></i>
          {{ discovering ? 'Подключение...' : 'Проверить и загрузить из iiko' }}
        </button>
      </div>
      <p v-else class="iiko-hint">
        <i class="fas fa-info-circle"></i>
        После создания кафе станут доступны автозагрузка организаций/залов, регистрация вебхука и синхронизация.
      </p>

      <div v-if="discoveredOrgs.length" class="iiko-field">
        <label>Выберите организацию из iikoCloud</label>
        <select :value="modelValue.iiko_organization_id" @change="onSelectOrganization($event.target.value)">
          <option value="">— Выберите организацию —</option>
          <option v-for="org in discoveredOrgs" :key="org.id" :value="org.id">
            {{ org.name }} ({{ org.id }})
          </option>
        </select>
      </div>

      <div class="iiko-field">
        <label>ID организации в iikoCloud (UUID)</label>
        <input
          type="text"
          :value="modelValue.iiko_organization_id"
          @input="updateField('iiko_organization_id', $event.target.value)"
          placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
        />
      </div>

      <div v-if="discoveredTerminals.length" class="iiko-field">
        <label>Терминальная группа</label>
        <select :value="modelValue.terminal_group_id" @change="updateField('terminal_group_id', $event.target.value)">
          <option value="">— Все / не выбрана —</option>
          <option v-for="tg in discoveredTerminals" :key="tg.id" :value="tg.id">
            {{ tg.name }}
          </option>
        </select>
      </div>
      <div v-else class="iiko-field">
        <label>ID терминальной группы (опционально)</label>
        <input
          type="text"
          :value="modelValue.terminal_group_id"
          @input="updateField('terminal_group_id', $event.target.value)"
          placeholder="UUID терминальной группы"
        />
      </div>

      <div v-if="availableSections.length" class="iiko-field">
        <label>Залы для импорта (если ничего не отмечено — все залы)</label>
        <div class="sections-list">
          <label v-for="sec in availableSections" :key="sec.id" class="checkbox-label section-item">
            <input
              type="checkbox"
              :checked="(modelValue.restaurant_section_ids || []).includes(sec.id)"
              @change="toggleSection(sec.id, $event.target.checked)"
            />
            <span>{{ sec.name }} ({{ (sec.tables || []).length }} ст.)</span>
          </label>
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
            @click="handleSync"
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
  </div>
</template>

<script>
import { ref, computed, watch } from 'vue'
import { iikoApi } from './iikoApi'

export default {
  name: 'IikoConfigSection',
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
  emits: ['update:modelValue', 'config-saved'],
  setup(props, { emit }) {
    const meta = ref({
      has_api_login: false,
      masked_api_login: '',
      webhook_url: '',
      webhook_registered_at: null,
      last_sync_at: null,
      last_webhook_at: null,
      last_error: '',
      restaurant_sections_cache: [],
    })
    const discoveredOrgs = ref([])
    const discoveredTerminals = ref([])
    const discoveredSections = ref([])
    const discovering = ref(false)
    const registeringWebhook = ref(false)
    const syncing = ref(false)
    const statusMessage = ref('')
    const errorMessage = ref('')
    const showEvents = ref(false)
    const loadingEvents = ref(false)
    const events = ref([])

    const availableSections = computed(() => {
      if (discoveredSections.value.length) return discoveredSections.value
      return meta.value.restaurant_sections_cache || []
    })

    const updateField = (key, value) => {
      emit('update:modelValue', {
        ...props.modelValue,
        [key]: value,
      })
    }

    const onSelectOrganization = (orgId) => {
      const org = discoveredOrgs.value.find((o) => o.id === orgId)
      emit('update:modelValue', {
        ...props.modelValue,
        iiko_organization_id: orgId,
        iiko_organization_name: org ? org.name : props.modelValue.iiko_organization_name,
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

    const loadConfig = async (cafeId) => {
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
          webhook_url: '',
          webhook_registered_at: null,
          last_sync_at: null,
          last_webhook_at: null,
          last_error: '',
          restaurant_sections_cache: [],
        }
        return
      }

      try {
        const data = await iikoApi.getConfig(cafeId)
        meta.value = {
          has_api_login: data.has_api_login,
          masked_api_login: data.masked_api_login,
          webhook_url: data.webhook_url,
          webhook_registered_at: data.webhook_registered_at,
          last_sync_at: data.last_sync_at,
          last_webhook_at: data.last_webhook_at,
          last_error: data.last_error,
          restaurant_sections_cache: data.restaurant_sections_cache || [],
        }
        emit('update:modelValue', {
          is_enabled: Boolean(data.is_enabled),
          api_base_url: data.api_base_url || 'https://api-ru.iiko.services',
          api_login: '',
          iiko_organization_id: data.iiko_organization_id || '',
          iiko_organization_name: data.iiko_organization_name || '',
          terminal_group_id: data.terminal_group_id || '',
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
      statusMessage.value = ''
      errorMessage.value = ''
      try {
        const data = await iikoApi.discover(props.cafeId, {
          api_login: props.modelValue.api_login,
          api_base_url: props.modelValue.api_base_url,
          iiko_organization_id: props.modelValue.iiko_organization_id,
        })
        discoveredOrgs.value = data.organizations || []
        discoveredTerminals.value = data.terminal_groups || []
        discoveredSections.value = data.restaurant_sections || []

        if (!props.modelValue.iiko_organization_id && discoveredOrgs.value.length === 1) {
          onSelectOrganization(discoveredOrgs.value[0].id)
        }
        if (!props.modelValue.terminal_group_id && discoveredTerminals.value.length === 1) {
          updateField('terminal_group_id', discoveredTerminals.value[0].id)
        }
        statusMessage.value = `Подключение успешно: найдено организаций — ${discoveredOrgs.value.length}, залов — ${discoveredSections.value.length}.`
      } catch (err) {
        errorMessage.value = err.response?.data?.error || 'Ошибка подключения к iikoCloud'
      } finally {
        discovering.value = false
      }
    }

    const handleRegisterWebhook = async () => {
      if (!props.cafeId) return
      registeringWebhook.value = true
      statusMessage.value = ''
      errorMessage.value = ''
      try {
        // Сначала сохраняем текущие настройки перед регистрацией вебхука
        await iikoApi.saveConfig(props.cafeId, props.modelValue)
        const res = await iikoApi.registerWebhook(props.cafeId)
        if (res.config) {
          meta.value.webhook_registered_at = res.config.webhook_registered_at
          meta.value.has_api_login = res.config.has_api_login
          meta.value.masked_api_login = res.config.masked_api_login
          meta.value.last_error = ''
        }
        statusMessage.value = res.message || 'Вебхук зарегистрирован в iikoCloud.'
        emit('config-saved')
      } catch (err) {
        errorMessage.value = err.response?.data?.error || 'Не удалось зарегистрировать вебхук'
      } finally {
        registeringWebhook.value = false
      }
    }

    const handleSync = async () => {
      if (!props.cafeId) return
      syncing.value = true
      statusMessage.value = ''
      errorMessage.value = ''
      try {
        await iikoApi.saveConfig(props.cafeId, props.modelValue)
        const res = await iikoApi.triggerSync(props.cafeId)
        statusMessage.value = res.message || 'Синхронизация запущена в фоне.'
      } catch (err) {
        errorMessage.value = err.response?.data?.error || 'Не удалось запустить синхронизацию'
      } finally {
        syncing.value = false
      }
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
      discoveredOrgs,
      discoveredTerminals,
      availableSections,
      discovering,
      registeringWebhook,
      syncing,
      statusMessage,
      errorMessage,
      showEvents,
      loadingEvents,
      events,
      updateField,
      onSelectOrganization,
      toggleSection,
      handleDiscover,
      handleRegisterWebhook,
      handleSync,
      copyWebhookUrl,
      toggleEvents,
      formatDateTime,
    }
  },
}
</script>

<style scoped>
.iiko-module-box {
  border: 1px solid #d9e2ec;
  border-radius: 8px;
  padding: 1rem;
  background: #f8fafc;
}

.iiko-toggle-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
}

.iiko-main-toggle {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  cursor: pointer;
  color: #1e293b;
}

.iiko-main-toggle input[type='checkbox'] {
  width: 1.15rem;
  height: 1.15rem;
}

.iiko-pill {
  font-size: 0.75rem;
  font-weight: 600;
  padding: 0.2rem 0.6rem;
  border-radius: 999px;
  background: #e2e8f0;
  color: #475569;
}

.iiko-pill.active {
  background: #dcfce7;
  color: #166534;
}

.iiko-fields {
  margin-top: 1rem;
  padding-top: 1rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}

.iiko-field {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.iiko-field label {
  font-size: 0.88rem;
  font-weight: 500;
  color: #334155;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.iiko-field input,
.iiko-field select {
  padding: 0.65rem 0.75rem;
  border: 1px solid #cbd5e1;
  border-radius: 4px;
  font-size: 0.92rem;
  background: #fff;
}

.key-saved-badge {
  font-size: 0.78rem;
  color: #16a34a;
  font-weight: 500;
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
  gap: 0.5rem;
  font-size: 0.9rem;
  color: #334155;
  cursor: pointer;
}

.sections-list {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  max-height: 140px;
  overflow-y: auto;
  padding: 0.5rem;
  background: #fff;
  border: 1px solid #cbd5e1;
  border-radius: 4px;
}

.section-item {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.88rem;
}

.iiko-action-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.iiko-btn {
  border: none;
  border-radius: 4px;
  padding: 0.55rem 0.9rem;
  font-size: 0.86rem;
  font-weight: 500;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  color: #fff;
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
  padding: 0.55rem 0.75rem;
}

.iiko-webhook-block {
  margin-top: 0.25rem;
  padding-top: 0.75rem;
  border-top: 1px dashed #cbd5e1;
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}

.webhook-url-row {
  display: flex;
  gap: 0.4rem;
}

.webhook-url-row input {
  flex: 1;
  font-family: monospace;
  font-size: 0.82rem;
  padding: 0.5rem 0.6rem;
  border: 1px solid #cbd5e1;
  border-radius: 4px;
  background: #f1f5f9;
  color: #334155;
}

.iiko-status-meta {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  font-size: 0.8rem;
  color: #64748b;
}

.iiko-hint {
  margin: 0;
  font-size: 0.82rem;
  color: #64748b;
}

.iiko-msg {
  font-size: 0.84rem;
  padding: 0.55rem 0.75rem;
  border-radius: 4px;
}

.iiko-msg.success {
  background: #dcfce7;
  color: #166534;
}

.iiko-msg.error {
  background: #fee2e2;
  color: #991b1b;
}

.link-btn {
  background: none;
  border: none;
  color: #2563eb;
  cursor: pointer;
  padding: 0;
  font-size: 0.84rem;
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.events-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.78rem;
  background: #fff;
}

.events-table th,
.events-table td {
  border: 1px solid #e2e8f0;
  padding: 0.35rem 0.45rem;
  text-align: left;
}

.ev-badge {
  padding: 0.12rem 0.4rem;
  border-radius: 4px;
  font-weight: 600;
  font-size: 0.72rem;
}

.ev-badge.processed {
  background: #dcfce7;
  color: #166534;
}

.ev-badge.ignored {
  background: #f1f5f9;
  color: #475569;
}

.ev-badge.failed {
  background: #fee2e2;
  color: #991b1b;
}

.ev-badge.queued {
  background: #fef9c3;
  color: #854d0e;
}

.ev-error {
  max-width: 160px;
  word-break: break-word;
}
</style>
