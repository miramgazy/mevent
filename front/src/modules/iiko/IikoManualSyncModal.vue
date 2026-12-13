<template>
  <Teleport to="body">
    <div v-if="show" class="iiko-sync-overlay" @click.self="handleClose">
      <div class="iiko-sync-modal" role="dialog" aria-modal="true" aria-labelledby="iiko-sync-title">
        <div class="iiko-sync-header">
          <div>
            <h3 id="iiko-sync-title">
              <i class="fas fa-sync-alt"></i>
              <span>Ручная синхронизация с iikoCloud</span>
            </h3>
            <p v-if="cafeName" class="iiko-sync-subtitle">{{ cafeName }}</p>
          </div>
          <button type="button" class="iiko-sync-close" :disabled="submitting" @click="handleClose" aria-label="Закрыть">
            <i class="fas fa-times"></i>
          </button>
        </div>

        <form class="iiko-sync-body" @submit.prevent="submitSync">
          <div class="sync-field">
            <label for="iiko-sync-preset">Период выгрузки</label>
            <select id="iiko-sync-preset" v-model="preset" @change="applyPreset(preset)">
              <option value="current_month">Текущий месяц</option>
              <option value="next_month">За месяц вперёд</option>
              <option value="next_3_months">За три месяца вперёд</option>
              <option value="next_6_months">За полгода</option>
              <option value="custom">Произвольный период</option>
            </select>
          </div>

          <div class="sync-dates-grid">
            <div class="sync-field">
              <label for="iiko-sync-from">Дата с</label>
              <input
                id="iiko-sync-from"
                v-model="dateFrom"
                type="date"
                required
                @input="onManualDateChange"
              />
            </div>

            <div class="sync-field">
              <label for="iiko-sync-to">Дата по</label>
              <input
                id="iiko-sync-to"
                v-model="dateTo"
                type="date"
                required
                @input="onManualDateChange"
              />
            </div>
          </div>

          <div v-if="rangeSummary" class="sync-range-pill">
            <i class="fas fa-calendar-alt"></i>
            <span>{{ rangeSummary }}</span>
          </div>

          <div v-if="errorText" class="sync-error-box">
            <i class="fas fa-exclamation-circle"></i>
            <span>{{ errorText }}</span>
          </div>

          <div class="iiko-sync-footer">
            <button type="button" class="sync-btn secondary" :disabled="submitting" @click="handleClose">
              Отмена
            </button>
            <button type="submit" class="sync-btn primary" :disabled="submitting || !cafeId">
              <i :class="submitting ? 'fas fa-spinner fa-spin' : 'fas fa-sync-alt'"></i>
              <span>{{ submitting ? 'Запуск...' : 'Запустить синхронизацию' }}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { iikoApi } from './iikoApi'

const props = defineProps({
  show: {
    type: Boolean,
    default: false,
  },
  cafeId: {
    type: Number,
    default: null,
  },
  cafeName: {
    type: String,
    default: '',
  },
  defaultPreset: {
    type: String,
    default: 'next_month',
  },
  beforeSync: {
    type: Function,
    default: null,
  },
})

const emit = defineEmits(['close', 'synced'])

const preset = ref(props.defaultPreset || 'next_month')
const dateFrom = ref('')
const dateTo = ref('')
const submitting = ref(false)
const errorText = ref('')

const pad = (n) => String(n).padStart(2, '0')
const toIsoDate = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
const formatDisplayDate = (iso) => {
  if (!iso) return ''
  const [y, m, d] = iso.split('-')
  return d && m && y ? `${d}.${m}.${y}` : iso
}

const addMonths = (baseDate, months) => {
  const result = new Date(baseDate.getFullYear(), baseDate.getMonth(), baseDate.getDate())
  const targetMonth = result.getMonth() + months
  result.setMonth(targetMonth)
  // Корректировка переполнения конца месяца (например, 31 января + 1 мес -> 28/29 февраля)
  if (result.getMonth() !== ((targetMonth % 12) + 12) % 12) {
    result.setDate(0)
  }
  return result
}

const applyPreset = (selected) => {
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())

  if (selected === 'current_month') {
    const firstDay = new Date(today.getFullYear(), today.getMonth(), 1)
    const lastDay = new Date(today.getFullYear(), today.getMonth() + 1, 0)
    dateFrom.value = toIsoDate(firstDay)
    dateTo.value = toIsoDate(lastDay)
  } else if (selected === 'next_month') {
    dateFrom.value = toIsoDate(today)
    dateTo.value = toIsoDate(addMonths(today, 1))
  } else if (selected === 'next_3_months') {
    dateFrom.value = toIsoDate(today)
    dateTo.value = toIsoDate(addMonths(today, 3))
  } else if (selected === 'next_6_months') {
    dateFrom.value = toIsoDate(today)
    dateTo.value = toIsoDate(addMonths(today, 6))
  }
  errorText.value = ''
}

const onManualDateChange = () => {
  preset.value = 'custom'
  errorText.value = ''
}

watch(
  () => props.show,
  (isOpen) => {
    if (isOpen) {
      errorText.value = ''
      preset.value = props.defaultPreset || 'next_month'
      applyPreset(preset.value)
    }
  },
  { immediate: true }
)

const rangeDays = computed(() => {
  if (!dateFrom.value || !dateTo.value) return null
  const from = new Date(`${dateFrom.value}T00:00:00`)
  const to = new Date(`${dateTo.value}T00:00:00`)
  const diff = Math.round((to - from) / (1000 * 60 * 60 * 24)) + 1
  return Number.isFinite(diff) ? diff : null
})

const rangeSummary = computed(() => {
  if (!dateFrom.value || !dateTo.value || rangeDays.value === null || rangeDays.value <= 0) return ''
  return `Период: ${formatDisplayDate(dateFrom.value)} — ${formatDisplayDate(dateTo.value)} (${rangeDays.value} дн.)`
})

const extractError = (err) => {
  const data = err?.response?.data
  if (typeof data === 'string' && data.trim()) return data
  if (data && typeof data === 'object') {
    if (data.error) return data.error
    if (data.detail) return data.detail
    const first = Object.values(data).flat()[0]
    if (first) return String(first)
  }
  return err?.message || 'Не удалось запустить синхронизацию с iikoCloud'
}

const handleClose = () => {
  if (submitting.value) return
  emit('close')
}

const submitSync = async () => {
  if (!props.cafeId) return
  errorText.value = ''

  if (!dateFrom.value || !dateTo.value) {
    errorText.value = 'Укажите дату начала и дату окончания периода.'
    return
  }
  if (dateTo.value < dateFrom.value) {
    errorText.value = 'Дата окончания не может быть раньше даты начала.'
    return
  }
  if (rangeDays.value && rangeDays.value > 366) {
    errorText.value = 'Максимальный период ручной выгрузки — 366 дней.'
    return
  }

  submitting.value = true
  try {
    if (typeof props.beforeSync === 'function') {
      await props.beforeSync()
    }
    const res = await iikoApi.triggerSync(props.cafeId, {
      date_from: dateFrom.value,
      date_to: dateTo.value,
    })
    emit('synced', {
      ...res,
      date_from: dateFrom.value,
      date_to: dateTo.value,
    })
    emit('close')
  } catch (err) {
    errorText.value = extractError(err)
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.iiko-sync-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.58);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
  z-index: 2100;
}

.iiko-sync-modal {
  width: 100%;
  max-width: 480px;
  background: var(--bg-surface, #ffffff);
  color: var(--text-primary, #0f172a);
  border: 1px solid var(--border-color, #e2e8f0);
  border-radius: 14px;
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.25);
  overflow: hidden;
}

.iiko-sync-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 1.1rem 1.25rem;
  border-bottom: 1px solid var(--border-color, #e2e8f0);
  background: var(--bg-surface-2, #f8fafc);
}

.iiko-sync-header h3 {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  color: var(--text-primary, #0f172a);
}

.iiko-sync-header h3 i {
  color: var(--accent, #4f46e5);
}

.iiko-sync-subtitle {
  margin: 0.25rem 0 0;
  font-size: 0.84rem;
  color: var(--text-muted, #64748b);
}

.iiko-sync-close {
  border: none;
  background: transparent;
  color: var(--text-muted, #64748b);
  cursor: pointer;
  width: 32px;
  height: 32px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background 0.15s ease, color 0.15s ease;
}

.iiko-sync-close:hover {
  background: var(--border-color, #e2e8f0);
  color: var(--text-primary, #0f172a);
}

.iiko-sync-body {
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.sync-field {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}

.sync-field label {
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--text-secondary, #334155);
}

.sync-field select,
.sync-field input[type='date'] {
  width: 100%;
  box-sizing: border-box;
  padding: 0.6rem 0.75rem;
  border: 1px solid var(--border-color, #cbd5e1);
  border-radius: 9px;
  background: var(--bg-input, var(--bg-surface, #ffffff));
  color: var(--text-primary, #0f172a);
  font-size: 0.92rem;
}

.sync-field select:focus,
.sync-field input[type='date']:focus {
  outline: none;
  border-color: var(--accent, #4f46e5);
  box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.15);
}

.sync-dates-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.85rem;
}

.sync-range-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.55rem 0.8rem;
  border-radius: 8px;
  background: var(--bg-surface-2, #f1f5f9);
  border: 1px solid var(--border-color, #e2e8f0);
  color: var(--text-secondary, #334155);
  font-size: 0.84rem;
  font-weight: 500;
}

.sync-range-pill i {
  color: var(--accent, #4f46e5);
}

.sync-error-box {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  padding: 0.65rem 0.85rem;
  border-radius: 8px;
  background: var(--danger-soft, #fee2e2);
  color: var(--danger-text, #991b1b);
  font-size: 0.85rem;
}

.iiko-sync-footer {
  display: flex;
  justify-content: flex-end;
  gap: 0.65rem;
  padding-top: 0.4rem;
}

.sync-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.58rem 1rem;
  border-radius: 9px;
  font-size: 0.88rem;
  font-weight: 600;
  cursor: pointer;
  border: 1px solid transparent;
  transition: opacity 0.15s ease, background 0.15s ease;
}

.sync-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.sync-btn.secondary {
  background: var(--bg-surface-2, #f1f5f9);
  color: var(--text-primary, #0f172a);
  border-color: var(--border-color, #cbd5e1);
}

.sync-btn.primary {
  background: var(--accent, #4f46e5);
  color: #ffffff;
}

.sync-btn.primary:hover:not(:disabled) {
  opacity: 0.92;
}

@media (max-width: 480px) {
  .sync-dates-grid {
    grid-template-columns: 1fr;
  }
}
</style>
