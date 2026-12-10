<template>
  <div class="settings-page">
    <div class="page-header">
      <div>
        <h1 class="page-heading">Системные настройки</h1>
        <p class="page-subtitle">
          Управление интеграцией WhatsApp Business API (Meta) и почтовым сервером SMTP.
          Все секретные ключи шифруются в базе данных (Fernet) ключом из <code>.env</code>.
        </p>
      </div>
      <div class="security-pill">
        <i class="fas fa-shield-alt"></i>
        <span>Секреты шифруются в БД</span>
      </div>
    </div>

    <!-- Табы разделов -->
    <div class="settings-tabs">
      <button
        type="button"
        :class="['tab-btn', { active: activeTab === 'waba' }]"
        @click="activeTab = 'waba'"
      >
        <i class="fab fa-whatsapp"></i>
        <span>WhatsApp Business (WABA)</span>
      </button>
      <button
        type="button"
        :class="['tab-btn', { active: activeTab === 'email' }]"
        @click="activeTab = 'email'"
      >
        <i class="fas fa-envelope"></i>
        <span>Настройки Email (SMTP)</span>
      </button>
      <button
        type="button"
        :class="['tab-btn', { active: activeTab === 'iiko' }]"
        @click="activeTab = 'iiko'"
      >
        <i class="fas fa-plug"></i>
        <span>iikoCloud API v2</span>
      </button>
    </div>

    <div v-if="loading" class="state-card">
      <i class="fas fa-spinner fa-spin"></i>
      <span>Загрузка настроек...</span>
    </div>

    <!-- ==================== WABA TAB ==================== -->
    <div v-else-if="activeTab === 'waba'" class="tab-content">
      <form @submit.prevent="saveSettings" class="settings-card">
        <div class="card-header">
          <div>
            <h2>Meta WhatsApp Business Cloud API</h2>
            <p class="card-desc">
              Введите System User Permanent Token и WABA ID, чтобы загрузить доступные номера и шаблоны Meta.
            </p>
          </div>
          <label class="switch-label">
            <input type="checkbox" v-model="form.waba_enabled" />
            <span>{{ form.waba_enabled ? 'Активно' : 'Выключено' }}</span>
          </label>
        </div>

        <div class="form-grid">
          <div class="field full">
            <label>
              <span>Meta Access Token (System User Permanent Token)</span>
              <span v-if="meta.has_waba_access_token" class="encrypted-badge">
                <i class="fas fa-lock"></i>
                зашифрован ({{ meta.masked_waba_access_token }})
              </span>
            </label>
            <div class="secret-input-wrap">
              <input
                :type="showWabaToken ? 'text' : 'password'"
                v-model="form.waba_access_token"
                :placeholder="
                  meta.has_waba_access_token
                    ? 'Оставьте пустым, чтобы сохранить текущий токен'
                    : 'EAAG... (System User Permanent Token)'
                "
                autocomplete="new-password"
              />
              <button type="button" class="eye-btn" @click="showWabaToken = !showWabaToken">
                <i :class="showWabaToken ? 'fas fa-eye-slash' : 'fas fa-eye'"></i>
              </button>
            </div>
          </div>

          <div class="field">
            <label>WhatsApp Business Account ID (WABA ID)</label>
            <input
              type="text"
              v-model="form.waba_account_id"
              placeholder="Например: 109283746501928"
            />
          </div>

          <div class="field">
            <label>Версия Meta Graph API</label>
            <input type="text" v-model="form.waba_api_version" placeholder="v22.0" />
          </div>
        </div>

        <div class="actions-row">
          <button
            type="button"
            class="btn-accent"
            :disabled="syncingWaba"
            @click="syncWabaAll"
          >
            <i :class="syncingWaba ? 'fas fa-spinner fa-spin' : 'fas fa-cloud-download-alt'"></i>
            {{ syncingWaba ? 'Выгрузка из Meta...' : 'Выгрузить телефоны и шаблоны' }}
          </button>

          <button type="button" class="btn-outline" :disabled="loadingPhones" @click="fetchPhonesOnly">
            <i :class="loadingPhones ? 'fas fa-spinner fa-spin' : 'fas fa-phone'"></i>
            Обновить телефоны
          </button>

          <button type="button" class="btn-outline" :disabled="loadingTemplates" @click="fetchTemplatesOnly">
            <i :class="loadingTemplates ? 'fas fa-spinner fa-spin' : 'fas fa-file-alt'"></i>
            Обновить шаблоны
          </button>

          <button type="submit" class="btn-primary ml-auto" :disabled="saving">
            <i :class="saving ? 'fas fa-spinner fa-spin' : 'fas fa-save'"></i>
            {{ saving ? 'Сохранение...' : 'Сохранить настройки' }}
          </button>
        </div>

        <div v-if="meta.waba_last_synced_at" class="sync-meta">
          Последняя выгрузка из Meta: <strong>{{ formatDateTime(meta.waba_last_synced_at) }}</strong>
        </div>
        <div v-if="wabaError || meta.waba_last_error" class="alert error">
          <i class="fas fa-exclamation-circle"></i>
          <span>{{ wabaError || meta.waba_last_error }}</span>
        </div>
        <div v-if="wabaMessage" class="alert success">
          <i class="fas fa-check-circle"></i>
          <span>{{ wabaMessage }}</span>
        </div>
      </form>

      <!-- Доступные телефоны WABA -->
      <div class="settings-card">
        <div class="card-header">
          <div>
            <h3>Доступные номера телефонов ({{ phones.length }})</h3>
            <p class="card-desc">Нажмите на номер, чтобы выбрать его активным отправителем WhatsApp.</p>
          </div>
        </div>

        <div v-if="!phones.length" class="empty-block">
          Номера ещё не загружены. Введите Meta Access Token и WABA ID и нажмите «Выгрузить телефоны и шаблоны».
        </div>

        <div v-else class="phones-grid">
          <div
            v-for="phone in phones"
            :key="phone.id"
            :class="['phone-card', { selected: form.waba_selected_phone_id === phone.id }]"
            @click="selectPhone(phone)"
          >
            <div class="phone-top">
              <strong>{{ phone.display_phone_number || 'Без номера' }}</strong>
              <span v-if="form.waba_selected_phone_id === phone.id" class="selected-tag">
                <i class="fas fa-check-circle"></i> Выбран
              </span>
            </div>
            <div class="phone-verified">{{ phone.verified_name || 'Без подтверждённого имени' }}</div>
            <div class="phone-meta-row">
              <span class="mono-id">ID: {{ phone.id }}</span>
              <span v-if="phone.quality_rating" :class="['quality-pill', phone.quality_rating.toLowerCase()]">
                {{ phone.quality_rating }}
              </span>
              <span v-if="phone.status" class="status-tag">{{ phone.status }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Доступные шаблоны WABA -->
      <div class="settings-card">
        <div class="card-header wrap">
          <div>
            <h3>Доступные шаблоны сообщений ({{ filteredTemplates.length }} / {{ templates.length }})</h3>
            <p class="card-desc">
              Выберите шаблон по умолчанию для отправки уведомлений (активный:
              <strong>{{ form.waba_selected_template_name || 'не выбран' }}</strong>).
            </p>
          </div>
          <div class="template-filters">
            <input
              v-model="templateSearch"
              type="text"
              class="tpl-search"
              placeholder="Поиск шаблона..."
            />
            <select v-model="templateStatusFilter" class="tpl-select">
              <option value="all">Все статусы</option>
              <option value="APPROVED">APPROVED</option>
              <option value="PENDING">PENDING</option>
              <option value="REJECTED">REJECTED</option>
            </select>
          </div>
        </div>

        <div v-if="!templates.length" class="empty-block">
          Шаблоны ещё не загружены. Нажмите «Выгрузить телефоны и шаблоны» выше.
        </div>

        <div v-else-if="!filteredTemplates.length" class="empty-block">
          По фильтру шаблонов не найдено.
        </div>

        <div v-else class="templates-grid">
          <div
            v-for="tpl in filteredTemplates"
            :key="tpl.id || `${tpl.name}-${tpl.language}`"
            :class="[
              'template-card',
              {
                selected:
                  form.waba_selected_template_name === tpl.name &&
                  form.waba_selected_template_language === tpl.language,
              },
            ]"
            @click="selectTemplate(tpl)"
          >
            <div class="tpl-header">
              <strong class="tpl-name">{{ tpl.name }}</strong>
              <span :class="['tpl-status', (tpl.status || '').toLowerCase()]">
                {{ tpl.status || 'UNKNOWN' }}
              </span>
            </div>
            <div class="tpl-tags">
              <span class="mini-tag">{{ tpl.language || '—' }}</span>
              <span class="mini-tag">{{ tpl.category || '—' }}</span>
            </div>
            <p v-if="tpl.header_text" class="tpl-header-text">{{ tpl.header_text }}</p>
            <p class="tpl-body">{{ tpl.body_text || 'Нет текста BODY' }}</p>
          </div>
        </div>
      </div>
    </div>

    <!-- ==================== EMAIL SMTP TAB ==================== -->
    <div v-else-if="activeTab === 'email'" class="tab-content">
      <form @submit.prevent="saveSettings" class="settings-card">
        <div class="card-header">
          <div>
            <h2>Настройки почтового сервера (SMTP)</h2>
            <p class="card-desc">
              Когда опция включена, все письма (коды подтверждения броней и сброс пароля) отправляются
              через эти настройки вместо переменных <code>.env</code>.
            </p>
          </div>
          <label class="switch-label">
            <input type="checkbox" v-model="form.email_enabled" />
            <span>{{ form.email_enabled ? 'Использовать из БД' : 'Использовать .env' }}</span>
          </label>
        </div>

        <div class="presets-row">
          <span class="presets-label">Быстрые пресеты:</span>
          <button type="button" class="preset-chip" @click="applySmtpPreset('gmail')">Gmail (TLS 587)</button>
          <button type="button" class="preset-chip" @click="applySmtpPreset('yandex')">Yandex (SSL 465)</button>
          <button type="button" class="preset-chip" @click="applySmtpPreset('mailru')">Mail.ru (SSL 465)</button>
        </div>

        <div class="form-grid">
          <div class="field">
            <label>SMTP сервер (Host)</label>
            <input type="text" v-model="form.email_host" placeholder="smtp.gmail.com" />
          </div>

          <div class="field">
            <label>SMTP порт</label>
            <input type="number" v-model.number="form.email_port" placeholder="587" />
          </div>

          <div class="field">
            <label>SMTP логин / Email</label>
            <input type="text" v-model="form.email_host_user" placeholder="noreply@mevent.kz" />
          </div>

          <div class="field">
            <label>
              <span>SMTP пароль / App Password</span>
              <span v-if="meta.has_email_host_password" class="encrypted-badge">
                <i class="fas fa-lock"></i>
                зашифрован ({{ meta.masked_email_host_password }})
              </span>
            </label>
            <div class="secret-input-wrap">
              <input
                :type="showEmailPass ? 'text' : 'password'"
                v-model="form.email_host_password"
                :placeholder="
                  meta.has_email_host_password
                    ? 'Оставьте пустым, чтобы не менять пароль'
                    : 'Введите пароль приложения SMTP'
                "
                autocomplete="new-password"
              />
              <button type="button" class="eye-btn" @click="showEmailPass = !showEmailPass">
                <i :class="showEmailPass ? 'fas fa-eye-slash' : 'fas fa-eye'"></i>
              </button>
            </div>
          </div>

          <div class="field full">
            <label>Email отправителя (From)</label>
            <input
              type="text"
              v-model="form.default_from_email"
              placeholder="mEvent <noreply@mevent.kz>"
            />
          </div>
        </div>

        <div class="tls-row">
          <label class="checkbox-inline">
            <input type="checkbox" v-model="form.email_use_tls" @change="onTlsChange" />
            <span>Использовать TLS (STARTTLS, порт 587)</span>
          </label>
          <label class="checkbox-inline">
            <input type="checkbox" v-model="form.email_use_ssl" @change="onSslChange" />
            <span>Использовать SSL (порт 465)</span>
          </label>
        </div>

        <div class="actions-row">
          <button type="submit" class="btn-primary" :disabled="saving">
            <i :class="saving ? 'fas fa-spinner fa-spin' : 'fas fa-save'"></i>
            {{ saving ? 'Сохранение...' : 'Сохранить настройки Email' }}
          </button>
        </div>

        <div class="test-email-box">
          <h4>Проверка отправки</h4>
          <div class="test-email-row">
            <input
              v-model="testEmailRecipient"
              type="email"
              placeholder="Введите email для тестового письма"
            />
            <button
              type="button"
              class="btn-outline"
              :disabled="sendingTestEmail"
              @click="sendTestEmail"
            >
              <i :class="sendingTestEmail ? 'fas fa-spinner fa-spin' : 'fas fa-paper-plane'"></i>
              {{ sendingTestEmail ? 'Отправка...' : 'Отправить тест' }}
            </button>
          </div>
        </div>

        <div v-if="emailError" class="alert error">
          <i class="fas fa-exclamation-circle"></i>
          <span>{{ emailError }}</span>
        </div>
        <div v-if="emailMessage" class="alert success">
          <i class="fas fa-check-circle"></i>
          <span>{{ emailMessage }}</span>
        </div>
      </form>
    </div>

    <!-- ==================== IIKO API V2 TAB ==================== -->
    <div v-else-if="activeTab === 'iiko'" class="tab-content">
      <form @submit.prevent="saveSettings" class="settings-card">
        <div class="card-header">
          <div>
            <h2>iikoCloud API v2 (<code>/api/v2/access_token</code>)</h2>
            <p class="card-desc">
              Укажите глобальные реквизиты iikoCloud API v2 (<code>apiKey</code>, <code>appId</code> и <code>clientSecret</code>).
              Они хранятся в зашифрованном виде и автоматически используются всеми организациями, если для конкретного кафе не заданы свои.
            </p>
          </div>
          <span v-if="meta.has_iiko_api_login && form.iiko_app_id && meta.has_iiko_client_secret" class="encrypted-badge">
            <i class="fas fa-check-circle"></i> API v2 готов
          </span>
        </div>

        <div class="form-grid">
          <div class="field full">
            <label>
              <span>iiko API Login (<code>apiKey</code>)</span>
              <span v-if="meta.has_iiko_api_login" class="encrypted-badge">
                <i class="fas fa-lock"></i>
                зашифрован ({{ meta.masked_iiko_api_login }})
              </span>
            </label>
            <div class="secret-input-wrap">
              <input
                :type="showIikoApiKey ? 'text' : 'password'"
                v-model="form.iiko_api_login"
                :placeholder="
                  meta.has_iiko_api_login
                    ? 'Оставьте пустым, чтобы сохранить текущий apiKey'
                    : 'Вставьте iiko API Login (apiKey) из iikoWeb'
                "
                autocomplete="new-password"
              />
              <button type="button" class="eye-btn" @click="showIikoApiKey = !showIikoApiKey">
                <i :class="showIikoApiKey ? 'fas fa-eye-slash' : 'fas fa-eye'"></i>
              </button>
            </div>
          </div>

          <div class="field full">
            <label>iiko App ID (<code>appId</code>)</label>
            <input
              type="text"
              v-model.trim="form.iiko_app_id"
              placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
            />
          </div>

          <div class="field full">
            <label>
              <span>iiko Client Secret (<code>clientSecret</code>)</span>
              <span v-if="meta.has_iiko_client_secret" class="encrypted-badge">
                <i class="fas fa-lock"></i>
                зашифрован ({{ meta.masked_iiko_client_secret }})
              </span>
            </label>
            <div class="secret-input-wrap">
              <input
                :type="showIikoSecret ? 'text' : 'password'"
                v-model="form.iiko_client_secret"
                :placeholder="
                  meta.has_iiko_client_secret
                    ? 'Оставьте пустым, чтобы сохранить текущий секрет'
                    : 'Вставьте clientSecret из iiko Developer Portal'
                "
                autocomplete="new-password"
              />
              <button type="button" class="eye-btn" @click="showIikoSecret = !showIikoSecret">
                <i :class="showIikoSecret ? 'fas fa-eye-slash' : 'fas fa-eye'"></i>
              </button>
            </div>
          </div>
        </div>

        <div class="actions-row">
          <button type="submit" class="btn-primary ml-auto" :disabled="saving">
            <i :class="saving ? 'fas fa-spinner fa-spin' : 'fas fa-save'"></i>
            {{ saving ? 'Сохранение...' : 'Сохранить настройки iiko v2' }}
          </button>
        </div>

        <div v-if="iikoError" class="alert error">
          <i class="fas fa-exclamation-circle"></i>
          <span>{{ iikoError }}</span>
        </div>
        <div v-if="iikoMessage" class="alert success">
          <i class="fas fa-check-circle"></i>
          <span>{{ iikoMessage }}</span>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from '../plugins/axios'

const activeTab = ref('waba')
const loading = ref(true)
const saving = ref(false)
const syncingWaba = ref(false)
const loadingPhones = ref(false)
const loadingTemplates = ref(false)
const sendingTestEmail = ref(false)

const showWabaToken = ref(false)
const showEmailPass = ref(false)
const showIikoApiKey = ref(false)
const showIikoSecret = ref(false)

const wabaMessage = ref('')
const wabaError = ref('')
const emailMessage = ref('')
const emailError = ref('')
const iikoMessage = ref('')
const iikoError = ref('')
const testEmailRecipient = ref('')

const templateSearch = ref('')
const templateStatusFilter = ref('all')

const form = ref({
  waba_enabled: false,
  waba_api_version: 'v22.0',
  waba_access_token: '',
  waba_account_id: '',
  waba_selected_phone_id: '',
  waba_selected_phone_display: '',
  waba_selected_template_name: '',
  waba_selected_template_language: 'ru',
  email_enabled: false,
  email_host: 'smtp.gmail.com',
  email_port: 587,
  email_use_tls: true,
  email_use_ssl: false,
  email_host_user: '',
  email_host_password: '',
  default_from_email: '',
  iiko_api_login: '',
  iiko_app_id: '',
  iiko_client_secret: '',
})

const meta = ref({
  has_waba_access_token: false,
  masked_waba_access_token: '',
  has_email_host_password: false,
  masked_email_host_password: '',
  has_iiko_api_login: false,
  masked_iiko_api_login: '',
  has_iiko_client_secret: false,
  masked_iiko_client_secret: '',
  waba_last_synced_at: null,
  waba_last_error: '',
})

const phones = ref([])
const templates = ref([])

const filteredTemplates = computed(() => {
  const q = templateSearch.value.trim().toLowerCase()
  return templates.value.filter((tpl) => {
    if (templateStatusFilter.value !== 'all' && tpl.status !== templateStatusFilter.value) {
      return false
    }
    if (q) {
      const hay = `${tpl.name || ''} ${tpl.body_text || ''} ${tpl.category || ''} ${tpl.language || ''}`.toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
})

const applyServerData = (data) => {
  form.value.waba_enabled = Boolean(data.waba_enabled)
  form.value.waba_api_version = data.waba_api_version || 'v22.0'
  form.value.waba_access_token = ''
  form.value.waba_account_id = data.waba_account_id || ''
  form.value.waba_selected_phone_id = data.waba_selected_phone_id || ''
  form.value.waba_selected_phone_display = data.waba_selected_phone_display || ''
  form.value.waba_selected_template_name = data.waba_selected_template_name || ''
  form.value.waba_selected_template_language = data.waba_selected_template_language || 'ru'

  form.value.email_enabled = Boolean(data.email_enabled)
  form.value.email_host = data.email_host || 'smtp.gmail.com'
  form.value.email_port = data.email_port || 587
  form.value.email_use_tls = data.email_use_tls !== undefined ? Boolean(data.email_use_tls) : true
  form.value.email_use_ssl = Boolean(data.email_use_ssl)
  form.value.email_host_user = data.email_host_user || ''
  form.value.email_host_password = ''
  form.value.default_from_email = data.default_from_email || ''
  form.value.iiko_api_login = ''
  form.value.iiko_app_id = data.iiko_app_id || ''
  form.value.iiko_client_secret = ''

  meta.value = {
    has_waba_access_token: Boolean(data.has_waba_access_token),
    masked_waba_access_token: data.masked_waba_access_token || '',
    has_email_host_password: Boolean(data.has_email_host_password),
    masked_email_host_password: data.masked_email_host_password || '',
    has_iiko_api_login: Boolean(data.has_iiko_api_login),
    masked_iiko_api_login: data.masked_iiko_api_login || '',
    has_iiko_client_secret: Boolean(data.has_iiko_client_secret),
    masked_iiko_client_secret: data.masked_iiko_client_secret || '',
    waba_last_synced_at: data.waba_last_synced_at,
    waba_last_error: data.waba_last_error || '',
  }

  phones.value = data.waba_phones_cache || []
  templates.value = data.waba_templates_cache || []
}

const loadSettings = async () => {
  loading.value = true
  try {
    const { data } = await axios.get('/api/settings/')
    applyServerData(data)
  } catch (err) {
    wabaError.value = err.response?.data?.error || 'Не удалось загрузить системные настройки'
  } finally {
    loading.value = false
  }
}

const saveSettings = async () => {
  saving.value = true
  wabaMessage.value = ''
  wabaError.value = ''
  emailMessage.value = ''
  emailError.value = ''
  iikoMessage.value = ''
  iikoError.value = ''

  try {
    const { data } = await axios.put('/api/settings/', form.value)
    applyServerData(data)
    if (activeTab.value === 'waba') {
      wabaMessage.value = 'Настройки WABA успешно сохранены (секрет зашифрован в БД).'
    } else if (activeTab.value === 'email') {
      emailMessage.value = 'Настройки Email (SMTP) успешно сохранены (пароль зашифрован в БД).'
    } else {
      iikoMessage.value = 'Настройки iikoCloud API v2 успешно сохранены (Client Secret зашифрован в БД).'
    }
  } catch (err) {
    const errMsg =
      err.response?.data?.error ||
      (Array.isArray(err.response?.data?.non_field_errors) ? err.response.data.non_field_errors.join(' ') : null) ||
      'Не удалось сохранить настройки'
    if (activeTab.value === 'waba') wabaError.value = errMsg
    else if (activeTab.value === 'email') emailError.value = errMsg
    else iikoError.value = errMsg
  } finally {
    saving.value = false
  }
}

const syncWabaAll = async () => {
  syncingWaba.value = true
  wabaMessage.value = ''
  wabaError.value = ''
  try {
    const { data } = await axios.post('/api/settings/waba/sync/', {
      waba_access_token: form.value.waba_access_token,
      waba_account_id: form.value.waba_account_id,
      waba_api_version: form.value.waba_api_version,
    })
    if (data.settings) applyServerData(data.settings)
    wabaMessage.value = data.message || 'Телефоны и шаблоны успешно выгружены.'
  } catch (err) {
    wabaError.value = err.response?.data?.error || 'Ошибка выгрузки данных из Meta WABA API'
  } finally {
    syncingWaba.value = false
  }
}

const fetchPhonesOnly = async () => {
  loadingPhones.value = true
  wabaMessage.value = ''
  wabaError.value = ''
  try {
    const { data } = await axios.post('/api/settings/waba/phones/', {
      waba_access_token: form.value.waba_access_token,
      waba_account_id: form.value.waba_account_id,
      waba_api_version: form.value.waba_api_version,
    })
    if (data.settings) applyServerData(data.settings)
    wabaMessage.value = data.message || 'Телефоны обновлены.'
  } catch (err) {
    wabaError.value = err.response?.data?.error || 'Не удалось выгрузить телефоны'
  } finally {
    loadingPhones.value = false
  }
}

const fetchTemplatesOnly = async () => {
  loadingTemplates.value = true
  wabaMessage.value = ''
  wabaError.value = ''
  try {
    const { data } = await axios.post('/api/settings/waba/templates/', {
      waba_access_token: form.value.waba_access_token,
      waba_account_id: form.value.waba_account_id,
      waba_api_version: form.value.waba_api_version,
    })
    if (data.settings) applyServerData(data.settings)
    wabaMessage.value = data.message || 'Шаблоны обновлены.'
  } catch (err) {
    wabaError.value = err.response?.data?.error || 'Не удалось выгрузить шаблоны'
  } finally {
    loadingTemplates.value = false
  }
}

const selectPhone = (phone) => {
  form.value.waba_selected_phone_id = phone.id
  form.value.waba_selected_phone_display = phone.display_phone_number || ''
}

const selectTemplate = (tpl) => {
  form.value.waba_selected_template_name = tpl.name
  form.value.waba_selected_template_language = tpl.language || 'ru'
}

const onTlsChange = () => {
  if (form.value.email_use_tls) form.value.email_use_ssl = false
}

const onSslChange = () => {
  if (form.value.email_use_ssl) form.value.email_use_tls = false
}

const applySmtpPreset = (provider) => {
  if (provider === 'gmail') {
    form.value.email_host = 'smtp.gmail.com'
    form.value.email_port = 587
    form.value.email_use_tls = true
    form.value.email_use_ssl = false
  } else if (provider === 'yandex') {
    form.value.email_host = 'smtp.yandex.ru'
    form.value.email_port = 465
    form.value.email_use_tls = false
    form.value.email_use_ssl = true
  } else if (provider === 'mailru') {
    form.value.email_host = 'smtp.mail.ru'
    form.value.email_port = 465
    form.value.email_use_tls = false
    form.value.email_use_ssl = true
  }
}

const sendTestEmail = async () => {
  sendingTestEmail.value = true
  emailMessage.value = ''
  emailError.value = ''
  try {
    const { data } = await axios.post('/api/settings/email/test/', {
      test_email: testEmailRecipient.value,
      email_host: form.value.email_host,
      email_port: form.value.email_port,
      email_use_tls: form.value.email_use_tls,
      email_use_ssl: form.value.email_use_ssl,
      email_host_user: form.value.email_host_user,
      email_host_password: form.value.email_host_password,
      default_from_email: form.value.default_from_email,
    })
    emailMessage.value = data.message || 'Тестовое письмо отправлено.'
  } catch (err) {
    emailError.value = err.response?.data?.error || 'Не удалось отправить тестовое письмо'
  } finally {
    sendingTestEmail.value = false
  }
}

const formatDateTime = (dt) => {
  if (!dt) return ''
  return new Date(dt).toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

onMounted(() => {
  loadSettings()
})
</script>

<style scoped>
.settings-page {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 1rem;
  flex-wrap: wrap;
}

.page-heading {
  font-size: 1.55rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--text-primary);
  margin: 0;
}

.page-subtitle {
  margin: 0.3rem 0 0;
  font-size: 0.88rem;
  color: var(--text-muted);
  max-width: 720px;
}

.page-subtitle code {
  background: var(--bg-surface-2);
  padding: 0.1rem 0.35rem;
  border-radius: 4px;
  font-size: 0.84rem;
}

.security-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.45rem 0.85rem;
  border-radius: 999px;
  background: var(--success-soft);
  color: var(--success-text);
  font-size: 0.82rem;
  font-weight: 600;
}

.settings-tabs {
  display: inline-flex;
  gap: 0.4rem;
  padding: 0.35rem;
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  width: fit-content;
  flex-wrap: wrap;
}

.tab-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.6rem 1rem;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-secondary);
  font-size: 0.9rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.18s ease;
}

.tab-btn.active {
  background: var(--accent);
  color: #ffffff;
  font-weight: 600;
}

.tab-content {
  display: flex;
  flex-direction: column;
  gap: 1.15rem;
}

.settings-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-md);
  padding: 1.4rem;
  display: flex;
  flex-direction: column;
  gap: 1.1rem;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 1rem;
}

.card-header.wrap {
  flex-wrap: wrap;
}

.card-header h2,
.card-header h3 {
  margin: 0;
  font-size: 1.12rem;
  color: var(--text-primary);
}

.card-desc {
  margin: 0.25rem 0 0;
  font-size: 0.85rem;
  color: var(--text-muted);
}

.switch-label {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.4rem 0.75rem;
  border-radius: 999px;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--text-primary);
  cursor: pointer;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}

.field.full {
  grid-column: 1 / -1;
}

.field label {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
  font-size: 0.86rem;
  font-weight: 500;
  color: var(--text-secondary);
}

.field input {
  width: 100%;
  padding: 0.7rem 0.85rem;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  background: var(--bg-input);
  color: var(--text-primary);
  font-size: 0.92rem;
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
  right: 0.6rem;
  border: none;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  padding: 0.35rem;
}

.encrypted-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.76rem;
  font-weight: 600;
  color: var(--success-text);
  background: var(--success-soft);
  padding: 0.15rem 0.55rem;
  border-radius: 999px;
}

.actions-row {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  flex-wrap: wrap;
}

.ml-auto {
  margin-left: auto;
}

.btn-primary,
.btn-accent,
.btn-outline {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.62rem 1rem;
  border-radius: var(--radius-sm);
  font-size: 0.88rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.18s ease;
}

.btn-primary {
  background: var(--accent);
  color: #ffffff;
  border: 1px solid transparent;
}

.btn-primary:hover:not(:disabled) {
  background: var(--accent-hover);
}

.btn-accent {
  background: var(--success);
  color: #ffffff;
  border: 1px solid transparent;
}

.btn-accent:hover:not(:disabled) {
  filter: brightness(0.92);
}

.btn-outline {
  background: var(--bg-surface-2);
  color: var(--text-primary);
  border: 1px solid var(--border-strong);
}

.btn-outline:hover:not(:disabled) {
  border-color: var(--accent);
  background: var(--accent-soft);
}

.btn-primary:disabled,
.btn-accent:disabled,
.btn-outline:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.sync-meta {
  font-size: 0.82rem;
  color: var(--text-muted);
}

.alert {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.75rem 0.95rem;
  border-radius: var(--radius-sm);
  font-size: 0.88rem;
  font-weight: 500;
}

.alert.success {
  background: var(--success-soft);
  color: var(--success-text);
}

.alert.error {
  background: var(--danger-soft);
  color: var(--danger-text);
}

.empty-block {
  padding: 1.5rem;
  text-align: center;
  border-radius: var(--radius-sm);
  background: var(--bg-surface-2);
  border: 1px dashed var(--border-strong);
  color: var(--text-muted);
  font-size: 0.88rem;
}

/* Phones grid */
.phones-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 0.85rem;
}

.phone-card {
  padding: 0.95rem 1rem;
  border-radius: var(--radius-sm);
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  cursor: pointer;
  transition: all 0.18s ease;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.phone-card:hover {
  border-color: var(--accent);
}

.phone-card.selected {
  border-color: var(--accent);
  background: var(--accent-soft);
}

.phone-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
}

.phone-verified {
  font-size: 0.86rem;
  color: var(--text-secondary);
}

.phone-meta-row {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  flex-wrap: wrap;
  margin-top: 0.2rem;
}

.mono-id {
  font-family: monospace;
  font-size: 0.76rem;
  color: var(--text-muted);
}

.selected-tag {
  font-size: 0.74rem;
  font-weight: 600;
  color: var(--accent-text);
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.quality-pill,
.status-tag,
.mini-tag {
  font-size: 0.72rem;
  font-weight: 600;
  padding: 0.12rem 0.45rem;
  border-radius: 999px;
  background: var(--bg-surface);
  color: var(--text-secondary);
  border: 1px solid var(--border-color);
}

.quality-pill.green {
  background: var(--success-soft);
  color: var(--success-text);
  border-color: transparent;
}

.quality-pill.yellow {
  background: var(--warning-soft);
  color: var(--warning-text);
  border-color: transparent;
}

.quality-pill.red {
  background: var(--danger-soft);
  color: var(--danger-text);
  border-color: transparent;
}

/* Templates grid */
.template-filters {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.tpl-search,
.tpl-select {
  padding: 0.5rem 0.75rem;
  font-size: 0.86rem;
  border-radius: var(--radius-sm);
}

.templates-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
  gap: 0.9rem;
}

.template-card {
  padding: 0.95rem 1rem;
  border-radius: var(--radius-sm);
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  transition: all 0.18s ease;
}

.template-card:hover {
  border-color: var(--accent);
}

.template-card.selected {
  border-color: var(--accent);
  background: var(--accent-soft);
}

.tpl-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
}

.tpl-name {
  font-size: 0.92rem;
  color: var(--text-primary);
  word-break: break-word;
}

.tpl-status {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 0.15rem 0.5rem;
  border-radius: 999px;
  flex-shrink: 0;
}

.tpl-status.approved {
  background: var(--success-soft);
  color: var(--success-text);
}

.tpl-status.pending {
  background: var(--warning-soft);
  color: var(--warning-text);
}

.tpl-status.rejected {
  background: var(--danger-soft);
  color: var(--danger-text);
}

.tpl-tags {
  display: flex;
  gap: 0.4rem;
}

.tpl-header-text {
  margin: 0;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--text-primary);
}

.tpl-body {
  margin: 0;
  font-size: 0.82rem;
  color: var(--text-secondary);
  line-height: 1.45;
  white-space: pre-wrap;
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

/* Email SMTP extras */
.presets-row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.presets-label {
  font-size: 0.82rem;
  color: var(--text-muted);
}

.preset-chip {
  padding: 0.35rem 0.7rem;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface-2);
  color: var(--text-secondary);
  font-size: 0.8rem;
  cursor: pointer;
}

.preset-chip:hover {
  border-color: var(--accent);
  color: var(--accent-text);
  background: var(--accent-soft);
}

.tls-row {
  display: flex;
  gap: 1.25rem;
  flex-wrap: wrap;
}

.checkbox-inline {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.88rem;
  color: var(--text-secondary);
  cursor: pointer;
}

.test-email-box {
  margin-top: 0.5rem;
  padding-top: 1rem;
  border-top: 1px dashed var(--border-strong);
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
}

.test-email-box h4 {
  margin: 0;
  font-size: 0.92rem;
  color: var(--text-primary);
}

.test-email-row {
  display: flex;
  gap: 0.6rem;
  flex-wrap: wrap;
}

.test-email-row input {
  flex: 1;
  min-width: 220px;
  padding: 0.62rem 0.85rem;
}

.state-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 2rem;
  text-align: center;
  color: var(--text-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.6rem;
}

@media (max-width: 720px) {
  .form-grid {
    grid-template-columns: 1fr;
  }

  .ml-auto {
    margin-left: 0;
  }
}
</style>
