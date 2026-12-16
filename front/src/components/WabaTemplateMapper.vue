<template>
  <div class="mapper-card">
    <div class="mapper-header">
      <div>
        <h3>
          <i :class="iconClass"></i>
          <span>{{ title }}</span>
        </h3>
        <p class="mapper-desc">{{ description }}</p>
      </div>
      <span v-if="selectedTemplate" :class="['tpl-badge', (selectedTemplate.status || '').toLowerCase()]">
        {{ selectedTemplate.name }} ({{ selectedTemplate.language }}) · {{ selectedTemplate.status }}
      </span>
      <span v-else class="tpl-badge empty">Шаблон не выбран</span>
    </div>

    <!-- Выбор шаблона -->
    <div class="mapper-select-row">
      <div class="mapper-field">
        <label>Утверждённый шаблон Meta</label>
        <select :value="selectedKey" @change="onSelectTemplateKey($event.target.value)">
          <option value="">— Не использовать (выключено) —</option>
          <option v-for="tpl in sortedTemplates" :key="templateKey(tpl)" :value="templateKey(tpl)">
            {{ tpl.name }} [{{ tpl.language || 'ru' }}] — {{ tpl.status || 'UNKNOWN' }} ({{ tpl.category || '—' }})
          </option>
        </select>
      </div>
    </div>

    <template v-if="selectedTemplate">
      <div class="mapper-split">
        <!-- Левая колонка: маппинг переменных -->
        <div class="mapper-vars-col">
          <div v-if="!hasAnyVariables" class="no-vars-note">
            <i class="fas fa-info-circle"></i>
            <span>В этом шаблоне нет динамических переменных <code>&#123;&#123;1&#125;&#125;</code> — он отправляется как есть.</span>
          </div>

          <!-- HEADER переменные -->
          <div v-if="localMappings.header.length" class="var-group">
            <div class="var-group-title">
              <i class="fas fa-heading"></i>
              <span>Заголовок (HEADER)</span>
            </div>
            <div v-for="item in localMappings.header" :key="'h-' + item.index" class="var-row">
              <span class="var-token" v-text="tokenLabel(item.index)"></span>
              <select v-model="item.source" @change="emitMappings">
                <option value="">— Выберите поле —</option>
                <option v-for="ph in placeholders" :key="ph.key" :value="ph.key">
                  {{ ph.label }}
                </option>
              </select>
              <input
                v-if="item.source === 'static'"
                v-model="item.static_value"
                type="text"
                placeholder="Введите текст"
                @input="emitMappings"
              />
              <input
                v-else
                v-model="item.fallback"
                type="text"
                class="fallback-input"
                placeholder="Если пусто (—)"
                title="Значение по умолчанию, если поле пустое (Meta отклоняет пустые строки)"
                @input="emitMappings"
              />
            </div>
          </div>

          <!-- BODY переменные -->
          <div v-if="localMappings.body.length" class="var-group">
            <div class="var-group-title">
              <i class="fas fa-align-left"></i>
              <span>Текст сообщения (BODY)</span>
            </div>
            <div v-for="item in localMappings.body" :key="'b-' + item.index" class="var-row">
              <span class="var-token" v-text="tokenLabel(item.index)"></span>
              <select v-model="item.source" @change="emitMappings">
                <option value="">— Выберите поле —</option>
                <option v-for="ph in placeholders" :key="ph.key" :value="ph.key">
                  {{ ph.label }}
                </option>
              </select>
              <input
                v-if="item.source === 'static'"
                v-model="item.static_value"
                type="text"
                placeholder="Введите текст"
                @input="emitMappings"
              />
              <input
                v-else
                v-model="item.fallback"
                type="text"
                class="fallback-input"
                placeholder="Если пусто (—)"
                title="Значение по умолчанию, если поле пустое (Meta отклоняет пустые строки)"
                @input="emitMappings"
              />
            </div>
          </div>

          <!-- BUTTONS переменные (URL / COPY_CODE) -->
          <div v-if="localMappings.buttons.length" class="var-group">
            <div class="var-group-title">
              <i class="fas fa-hand-pointer"></i>
              <span>Кнопки (BUTTONS)</span>
            </div>
            <div
              v-for="item in localMappings.buttons"
              :key="'btn-' + item.index + '-' + item.sub_type"
              class="var-row"
            >
              <span class="var-token btn-token" :title="`Кнопка #${item.index + 1} (${item.sub_type})`">
                {{ item.sub_type === 'copy_code' ? 'Код' : 'URL' }} #{{ item.index + 1 }}
              </span>
              <select v-model="item.source" @change="emitMappings">
                <option value="">— Выберите поле —</option>
                <option v-for="ph in placeholders" :key="ph.key" :value="ph.key">
                  {{ ph.label }}
                </option>
              </select>
              <input
                v-if="item.source === 'static'"
                v-model="item.static_value"
                type="text"
                placeholder="Введите текст"
                @input="emitMappings"
              />
              <input
                v-else
                v-model="item.fallback"
                type="text"
                class="fallback-input"
                placeholder="Если пусто"
                @input="emitMappings"
              />
            </div>
          </div>
        </div>

        <!-- Правая колонка: живой предпросмотр WhatsApp -->
        <div class="mapper-preview-col">
          <div class="preview-title">
            <i class="fab fa-whatsapp"></i>
            <span>Предпросмотр сообщения</span>
          </div>
          <div class="wa-bubble">
            <div v-if="previewHeader" class="wa-header">{{ previewHeader }}</div>
            <div class="wa-body">{{ previewBody || 'Нет текста BODY' }}</div>
            <div v-if="previewFooter" class="wa-footer">{{ previewFooter }}</div>
            <div v-if="previewButtons.length" class="wa-buttons">
              <div v-for="(btn, idx) in previewButtons" :key="idx" class="wa-btn-chip">
                <i :class="btn.icon"></i>
                <span>{{ btn.text }}</span>
                <small v-if="btn.resolvedHint" class="wa-btn-hint">({{ btn.resolvedHint }})</small>
              </div>
            </div>
          </div>

          <!-- Тестовая отправка -->
          <div class="test-send-box">
            <label>Тестовая отправка этого шаблона</label>
            <div class="test-send-row">
              <input
                v-model="testPhone"
                type="tel"
                placeholder="+77081234567"
              />
              <button
                type="button"
                class="btn-test-wa"
                :disabled="sendingTest || !testPhone.trim()"
                @click="sendTest"
              >
                <i :class="sendingTest ? 'fas fa-spinner fa-spin' : 'fab fa-whatsapp'"></i>
                <span>{{ sendingTest ? 'Отправка...' : 'Тест' }}</span>
              </button>
            </div>
            <div v-if="testSuccess" class="test-msg success">
              <i class="fas fa-check-circle"></i>
              <span>{{ testSuccess }}</span>
            </div>
            <div v-if="testError" class="test-msg error">
              <i class="fas fa-exclamation-circle"></i>
              <span>{{ testError }}</span>
            </div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import axios from '../plugins/axios'

const props = defineProps({
  slotKey: {
    type: String,
    required: true,
  },
  title: {
    type: String,
    required: true,
  },
  description: {
    type: String,
    default: '',
  },
  iconClass: {
    type: String,
    default: 'fab fa-whatsapp',
  },
  templates: {
    type: Array,
    default: () => [],
  },
  placeholders: {
    type: Array,
    default: () => [],
  },
  templateName: {
    type: String,
    default: '',
  },
  templateLanguage: {
    type: String,
    default: 'ru',
  },
  mappings: {
    type: Object,
    default: () => ({}),
  },
  phoneNumberId: {
    type: String,
    default: '',
  },
})

const emit = defineEmits(['update:templateName', 'update:templateLanguage', 'update:mappings'])

const localMappings = ref({ header: [], body: [], buttons: [] })
const testPhone = ref('')
const sendingTest = ref(false)
const testSuccess = ref('')
const testError = ref('')

const templateKey = (tpl) => `${tpl.name || ''}||${tpl.language || 'ru'}`
const tokenLabel = (idx) => `{{${idx}}}`

const sortedTemplates = computed(() => {
  return [...(props.templates || [])].sort((a, b) => {
    const aOk = (a.status || '').toUpperCase() === 'APPROVED' ? 0 : 1
    const bOk = (b.status || '').toUpperCase() === 'APPROVED' ? 0 : 1
    if (aOk !== bOk) return aOk - bOk
    return `${a.name}-${a.language}`.localeCompare(`${b.name}-${b.language}`)
  })
})

const selectedKey = computed(() => {
  if (!props.templateName) return ''
  return `${props.templateName}||${props.templateLanguage || 'ru'}`
})

const selectedTemplate = computed(() => {
  if (!props.templateName) return null
  return (
    props.templates.find(
      (t) => t.name === props.templateName && (t.language || 'ru') === (props.templateLanguage || 'ru')
    ) ||
    props.templates.find((t) => t.name === props.templateName) ||
    null
  )
})

const extractPlaceholderIndices = (text) => {
  if (!text) return []
  const matches = [...String(text).matchAll(/\{\{(\d+)\}\}/g)]
  const set = new Set(matches.map((m) => Number(m[1])).filter((n) => !Number.isNaN(n) && n > 0))
  return [...set].sort((a, b) => a - b)
}

const parseTemplateStructure = (tpl) => {
  const headerIndices = []
  const bodyIndices = []
  const buttonVars = []
  let headerText = tpl?.header_text || ''
  let bodyText = tpl?.body_text || ''
  let footerText = ''
  const rawButtons = []

  const comps = Array.isArray(tpl?.components) ? tpl.components : []
  for (const comp of comps) {
    const type = (comp.type || '').toUpperCase()
    if (type === 'HEADER' && (comp.format || '').toUpperCase() === 'TEXT') {
      headerText = comp.text || headerText
    } else if (type === 'BODY') {
      bodyText = comp.text || bodyText
    } else if (type === 'FOOTER') {
      footerText = comp.text || ''
    } else if (type === 'BUTTONS' && Array.isArray(comp.buttons)) {
      comp.buttons.forEach((btn, idx) => {
        rawButtons.push({ ...btn, index: idx })
        const bType = (btn.type || '').toUpperCase()
        if (bType === 'URL' && btn.url && /\{\{\d+\}\}/.test(btn.url)) {
          buttonVars.push({ index: idx, sub_type: 'url', param_index: 1, text: btn.text || 'URL' })
        } else if (bType === 'COPY_CODE') {
          buttonVars.push({ index: idx, sub_type: 'copy_code', param_index: 1, text: btn.text || 'Скопировать код' })
        }
      })
    }
  }

  headerIndices.push(...extractPlaceholderIndices(headerText))
  bodyIndices.push(...extractPlaceholderIndices(bodyText))

  return { headerIndices, bodyIndices, buttonVars, headerText, bodyText, footerText, rawButtons }
}

const smartDefaultSource = (section, idx) => {
  if (props.slotKey === 'password_reset') {
    if (section === 'body' && idx === 1) return 'confirmation_code'
    if (section === 'buttons') return 'confirmation_code'
    return ''
  }
  if (section === 'header' && idx === 1) return 'client_name'
  return ''
}

const syncLocalMappingsFromProps = () => {
  const tpl = selectedTemplate.value
  if (!tpl) {
    localMappings.value = { header: [], body: [], buttons: [] }
    return
  }

  const parsed = parseTemplateStructure(tpl)
  const incoming = props.mappings && typeof props.mappings === 'object' ? props.mappings : {}

  const existingHeader = new Map((incoming.header || []).map((x) => [Number(x.index), x]))
  const existingBody = new Map((incoming.body || []).map((x) => [Number(x.index), x]))
  const existingButtons = new Map((incoming.buttons || []).map((x) => [Number(x.index), x]))

  const nextHeader = parsed.headerIndices.map((idx) => {
    const saved = existingHeader.get(idx)
    return {
      index: idx,
      source: saved?.source ?? smartDefaultSource('header', idx),
      fallback: saved?.fallback ?? '—',
      static_value: saved?.static_value ?? '',
    }
  })

  const nextBody = parsed.bodyIndices.map((idx) => {
    const saved = existingBody.get(idx)
    return {
      index: idx,
      source: saved?.source ?? smartDefaultSource('body', idx),
      fallback: saved?.fallback ?? '—',
      static_value: saved?.static_value ?? '',
    }
  })

  const nextButtons = parsed.buttonVars.map((b) => {
    const saved = existingButtons.get(b.index)
    return {
      index: b.index,
      sub_type: b.sub_type,
      param_index: b.param_index,
      source: saved?.source ?? smartDefaultSource('buttons', b.index),
      fallback: saved?.fallback ?? '',
      static_value: saved?.static_value ?? '',
    }
  })

  localMappings.value = {
    header: nextHeader,
    body: nextBody,
    buttons: nextButtons,
  }
}

watch(
  () => [props.templateName, props.templateLanguage, props.templates, props.mappings],
  () => {
    syncLocalMappingsFromProps()
  },
  { immediate: true, deep: true }
)

const emitMappings = () => {
  emit('update:mappings', {
    header: localMappings.value.header.map((x) => ({ ...x })),
    body: localMappings.value.body.map((x) => ({ ...x })),
    buttons: localMappings.value.buttons.map((x) => ({ ...x })),
  })
}

const onSelectTemplateKey = (key) => {
  testSuccess.value = ''
  testError.value = ''
  if (!key) {
    emit('update:templateName', '')
    emit('update:templateLanguage', 'ru')
    emit('update:mappings', { header: [], body: [], buttons: [] })
    return
  }
  const [name, lang] = key.split('||')
  emit('update:templateName', name)
  emit('update:templateLanguage', lang || 'ru')

  const tpl = props.templates.find((t) => t.name === name && (t.language || 'ru') === (lang || 'ru'))
  if (tpl) {
    const parsed = parseTemplateStructure(tpl)
    const fresh = {
      header: parsed.headerIndices.map((idx) => ({
        index: idx,
        source: smartDefaultSource('header', idx),
        fallback: '—',
        static_value: '',
      })),
      body: parsed.bodyIndices.map((idx) => ({
        index: idx,
        source: smartDefaultSource('body', idx),
        fallback: '—',
        static_value: '',
      })),
      buttons: parsed.buttonVars.map((b) => ({
        index: b.index,
        sub_type: b.sub_type,
        param_index: b.param_index,
        source: smartDefaultSource('buttons', b.index),
        fallback: '',
        static_value: '',
      })),
    }
    localMappings.value = fresh
    emit('update:mappings', fresh)
  }
}

const hasAnyVariables = computed(
  () =>
    localMappings.value.header.length > 0 ||
    localMappings.value.body.length > 0 ||
    localMappings.value.buttons.length > 0
)

const sampleByKey = computed(() => {
  const map = {}
  for (const ph of props.placeholders || []) {
    map[ph.key] = ph.sample || ph.label
  }
  return map
})

const resolveSampleValue = (item) => {
  if (!item) return '—'
  if (item.source === 'static') {
    return (item.static_value || '').trim() || item.fallback || '—'
  }
  if (!item.source) return `{{${item.index}}}`
  return sampleByKey.value[item.source] || item.fallback || '—'
}

const parsedStructure = computed(() =>
  selectedTemplate.value ? parseTemplateStructure(selectedTemplate.value) : null
)

const renderWithParams = (text, items) => {
  if (!text) return ''
  let out = String(text)
  for (const item of items || []) {
    out = out.replaceAll(`{{${item.index}}}`, resolveSampleValue(item))
  }
  return out
}

const previewHeader = computed(() =>
  parsedStructure.value ? renderWithParams(parsedStructure.value.headerText, localMappings.value.header) : ''
)

const previewBody = computed(() =>
  parsedStructure.value ? renderWithParams(parsedStructure.value.bodyText, localMappings.value.body) : ''
)

const previewFooter = computed(() => parsedStructure.value?.footerText || '')

const previewButtons = computed(() => {
  if (!parsedStructure.value) return []
  return parsedStructure.value.rawButtons.map((btn) => {
    const bType = (btn.type || '').toUpperCase()
    const mapped = localMappings.value.buttons.find((b) => b.index === btn.index)
    let icon = 'fas fa-external-link-alt'
    if (bType === 'COPY_CODE') icon = 'fas fa-copy'
    else if (bType === 'PHONE_NUMBER') icon = 'fas fa-phone'
    else if (bType === 'QUICK_REPLY') icon = 'fas fa-reply'
    return {
      text: btn.text || bType,
      icon,
      resolvedHint: mapped ? resolveSampleValue(mapped) : '',
    }
  })
})

const sendTest = async () => {
  if (!testPhone.value.trim() || sendingTest.value) return
  sendingTest.value = true
  testSuccess.value = ''
  testError.value = ''
  try {
    const { data } = await axios.post('/api/settings/waba/test/', {
      slot: props.slotKey,
      test_phone: testPhone.value.trim(),
      template_name: props.templateName,
      language_code: props.templateLanguage,
      mappings: localMappings.value,
      phone_number_id: props.phoneNumberId,
    })
    testSuccess.value = data.message || 'Тестовое сообщение отправлено.'
  } catch (err) {
    testError.value = err.response?.data?.error || 'Не удалось отправить тестовое сообщение'
  } finally {
    sendingTest.value = false
  }
}
</script>

<style scoped>
.mapper-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: 14px;
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.mapper-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.mapper-header h3 {
  margin: 0;
  font-size: 1.02rem;
  font-weight: 700;
  color: var(--text-primary);
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.mapper-header h3 i {
  color: var(--accent);
}

.mapper-desc {
  margin: 0.25rem 0 0;
  font-size: 0.83rem;
  color: var(--text-secondary);
}

.tpl-badge {
  display: inline-flex;
  align-items: center;
  padding: 0.24rem 0.65rem;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 700;
  background: var(--accent-soft, rgba(59, 130, 246, 0.14));
  color: var(--accent);
}

.tpl-badge.approved {
  background: var(--success-soft, rgba(16, 185, 129, 0.14));
  color: var(--success, #059669);
}

.tpl-badge.rejected {
  background: var(--danger-soft, rgba(239, 68, 68, 0.14));
  color: var(--danger, #dc2626);
}

.tpl-badge.empty {
  background: var(--bg-surface-muted);
  color: var(--text-secondary);
}

.mapper-select-row {
  display: flex;
  gap: 0.75rem;
}

.mapper-field {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.mapper-field label {
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.mapper-field select {
  width: 100%;
  padding: 0.6rem 0.8rem;
  border-radius: 10px;
  border: 1px solid var(--border-color);
  background: var(--bg-input, var(--bg-surface-muted));
  color: var(--text-primary);
  font-size: 0.9rem;
}

.mapper-split {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr);
  gap: 1.15rem;
  align-items: start;
}

.mapper-vars-col {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}

.no-vars-note {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.75rem 0.9rem;
  border-radius: 10px;
  background: var(--bg-surface-muted);
  color: var(--text-secondary);
  font-size: 0.84rem;
}

.var-group {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 0.85rem;
  border-radius: 12px;
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-color);
}

.var-group-title {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.8rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  color: var(--text-secondary);
}

.var-row {
  display: grid;
  grid-template-columns: 64px minmax(0, 1.4fr) minmax(0, 1fr);
  gap: 0.5rem;
  align-items: center;
}

.var-token {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0.35rem 0.4rem;
  border-radius: 8px;
  background: var(--accent-soft, rgba(59, 130, 246, 0.14));
  color: var(--accent);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.78rem;
  font-weight: 700;
}

.var-token.btn-token {
  background: rgba(16, 185, 129, 0.14);
  color: #059669;
}

.var-row select,
.var-row input {
  width: 100%;
  min-width: 0;
  padding: 0.48rem 0.62rem;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface);
  color: var(--text-primary);
  font-size: 0.84rem;
  box-sizing: border-box;
}

.mapper-preview-col {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}

.preview-title {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.82rem;
  font-weight: 700;
  color: var(--text-secondary);
}

.preview-title i {
  color: #16a34a;
}

.wa-bubble {
  padding: 0.9rem 1rem;
  border-radius: 14px;
  background: var(--success-soft, rgba(16, 185, 129, 0.09));
  border: 1px solid rgba(16, 185, 129, 0.25);
  color: var(--text-primary);
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  font-size: 0.86rem;
  line-height: 1.48;
  white-space: pre-wrap;
  word-break: break-word;
}

.wa-header {
  font-weight: 700;
  font-size: 0.92rem;
}

.wa-footer {
  font-size: 0.76rem;
  color: var(--text-secondary);
}

.wa-buttons {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  padding-top: 0.45rem;
  border-top: 1px dashed rgba(16, 185, 129, 0.3);
}

.wa-btn-chip {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  padding: 0.42rem 0.65rem;
  border-radius: 8px;
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  color: var(--accent);
  font-size: 0.82rem;
  font-weight: 600;
}

.wa-btn-hint {
  color: var(--text-secondary);
  font-weight: 400;
}

.test-send-box {
  padding: 0.85rem;
  border-radius: 12px;
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.test-send-box label {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.test-send-row {
  display: flex;
  gap: 0.5rem;
}

.test-send-row input {
  flex: 1;
  min-width: 0;
  padding: 0.5rem 0.7rem;
  border-radius: 9px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface);
  color: var(--text-primary);
  font-size: 0.86rem;
}

.btn-test-wa {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.5rem 0.9rem;
  border-radius: 9px;
  border: none;
  background: #16a34a;
  color: #ffffff;
  font-size: 0.84rem;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}

.btn-test-wa:hover:not(:disabled) {
  filter: brightness(1.06);
}

.btn-test-wa:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.test-msg {
  display: flex;
  align-items: flex-start;
  gap: 0.45rem;
  font-size: 0.8rem;
  line-height: 1.35;
}

.test-msg.success {
  color: var(--success, #059669);
}

.test-msg.error {
  color: var(--danger, #dc2626);
}

@media (max-width: 960px) {
  .mapper-split {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 600px) {
  .var-row {
    grid-template-columns: 56px 1fr;
  }
  .var-row .fallback-input {
    grid-column: 1 / -1;
  }
}
</style>
