<template>
  <Teleport to="body">
    <div v-if="show && booking" class="iiko-push-overlay" @click.self="handleClose">
      <div class="iiko-push-modal" role="dialog" aria-modal="true" aria-labelledby="iiko-push-title">
        <div class="iiko-push-header">
          <div>
            <h3 id="iiko-push-title">
              <i class="fas fa-paper-plane"></i>
              <span>Отправить банкет в iikoCloud</span>
            </h3>
            <p class="iiko-push-subtitle">
              {{ booking.cafe?.name || 'Заведение' }} · Заявка #{{ booking.id }}
            </p>
          </div>
          <button
            type="button"
            class="iiko-push-close"
            :disabled="submitting"
            @click="handleClose"
            aria-label="Закрыть"
          >
            <i class="fas fa-times"></i>
          </button>
        </div>

        <div class="iiko-push-body">
          <!-- Краткая сводка по заявке -->
          <div class="push-summary-card">
            <div class="push-summary-top">
              <strong>{{ booking.event_name || 'Банкет' }}</strong>
              <span class="push-summary-date">
                <i class="fas fa-calendar-day"></i>
                {{ formatDate(booking.date) }} · {{ formatTime(booking.time) }} ({{ booking.duration_hours || 2 }} ч.)
              </span>
            </div>
            <div class="push-summary-meta">
              <span><i class="fas fa-user"></i> {{ booking.client_name || 'Гость' }}</span>
              <span><i class="fas fa-phone"></i> {{ options?.normalized_phone || booking.client_phone || 'Нет телефона' }}</span>
              <span><i class="fas fa-users"></i> {{ booking.number_of_people || 1 }} чел.</span>
              <span v-if="booking.hall_data?.name">
                <i class="fas fa-door-open"></i> {{ booking.hall_data.name }}
              </span>
            </div>
          </div>

          <div v-if="loadingOptions" class="push-loading">
            <i class="fas fa-spinner fa-spin"></i>
            <span>Загрузка терминалов и столов iiko...</span>
          </div>

          <template v-else>
            <!-- Уже отправлено в iiko -->
            <div v-if="pushedResult || options?.already_pushed" class="push-status-panel" :class="statusBoxClass">
              <div class="push-status-row">
                <i :class="statusIconClass"></i>
                <div>
                  <div class="push-status-title">{{ statusMessage }}</div>
                  <div v-if="currentExternalId" class="push-status-id">
                    ID в iiko: <code>{{ currentExternalId }}</code>
                    <span v-if="currentIikoStatus"> · Статус: <strong>{{ currentIikoStatus }}</strong></span>
                  </div>
                </div>
              </div>
              <div class="push-status-actions">
                <button
                  v-if="currentExternalId"
                  type="button"
                  class="push-btn secondary sm"
                  :disabled="checkingStatus"
                  @click="handleCheckStatus"
                >
                  <i :class="checkingStatus ? 'fas fa-spinner fa-spin' : 'fas fa-sync-alt'"></i>
                  <span>Проверить статус в iiko</span>
                </button>
              </div>
            </div>

            <!-- Форма отправки (если заявка ещё не привязана к iiko) -->
            <form v-if="!currentExternalId" class="push-form" @submit.prevent="handleSubmit">
              <div v-if="options && !options.configured" class="push-error-box">
                <i class="fas fa-exclamation-triangle"></i>
                <span>Для этого заведения не настроено подключение iikoCloud (API-ключ или ID организации).</span>
              </div>

              <!-- Терминальная группа и её статус Онлайн/Офлайн -->
              <div v-if="terminalGroups.length" class="push-field">
                <div class="push-field-head">
                  <label for="iiko-push-tg">Терминальная группа (касса iikoFront)</label>
                  <span
                    v-if="selectedTerminalStatus === true"
                    class="tg-status-pill online"
                  >
                    <span class="tg-dot"></span>Касса онлайн
                  </span>
                  <span
                    v-else-if="selectedTerminalStatus === false"
                    class="tg-status-pill offline"
                  >
                    <span class="tg-dot"></span>Касса офлайн
                  </span>
                </div>
                <select
                  v-if="terminalGroups.length > 1"
                  id="iiko-push-tg"
                  v-model="selectedTerminalGroupId"
                  @change="onTerminalChange"
                >
                  <option v-for="tg in terminalGroups" :key="tg.id" :value="tg.id">
                    {{ tg.name || tg.id }}{{ tg.isAlive === true ? ' (Онлайн)' : tg.isAlive === false ? ' (Офлайн)' : '' }}
                  </option>
                </select>
                <div v-else class="single-terminal-line">
                  <i class="fas fa-desktop"></i>
                  <span>{{ selectedTerminalObj?.name || selectedTerminalGroupId }}</span>
                </div>

                <div v-if="selectedTerminalStatus === false" class="push-offline-box">
                  <i class="fas fa-exclamation-triangle"></i>
                  <span>
                    Главная касса <strong>{{ selectedTerminalObj?.name || 'выбранного терминала' }}</strong> сейчас <strong>офлайн</strong> в iikoCloud.
                    Создание банкета будет в статусе ожидания или завершится ошибкой, пока iikoFront не выйдет в сеть.
                  </span>
                </div>
              </div>

              <!-- Зал iiko + кнопка обновления справочника -->
              <div class="push-field">
                <div class="push-field-head">
                  <label for="iiko-push-section">Зал (секция) iiko</label>
                  <button
                    type="button"
                    class="push-refresh-link"
                    :disabled="refreshingSections"
                    @click="handleRefreshSections"
                  >
                    <i :class="refreshingSections ? 'fas fa-spinner fa-spin' : 'fas fa-sync-alt'"></i>
                    <span>{{ refreshingSections ? 'Обновление...' : 'Обновить из iiko' }}</span>
                  </button>
                </div>

                <select
                  v-if="filteredSections.length"
                  id="iiko-push-section"
                  v-model="selectedSectionId"
                  @change="onSectionChange"
                >
                  <option v-for="sec in filteredSections" :key="sec.id" :value="sec.id">
                    {{ sec.name || sec.id }} (столов: {{ (sec.tables || []).length }})
                  </option>
                </select>

                <div v-else class="push-warn-box">
                  <i class="fas fa-info-circle"></i>
                  <span>Список залов и столов пуст. Нажмите «Обновить из iiko», чтобы загрузить актуальную схему.</span>
                </div>
              </div>

              <!-- Столы выбранного зала -->
              <div v-if="currentSection" class="push-field">
                <label>Стол(ы) в зале «{{ currentSection.name }}» <span class="req">*</span></label>
                <div v-if="currentSectionTables.length" class="tables-grid">
                  <label
                    v-for="tbl in currentSectionTables"
                    :key="tbl.id"
                    :class="['table-chip', { selected: selectedTableIds.includes(tbl.id) }]"
                  >
                    <input
                      type="checkbox"
                      :value="tbl.id"
                      v-model="selectedTableIds"
                    />
                    <span class="table-chip-name">{{ formatTableLabel(tbl) }}</span>
                    <span v-if="tbl.seatingCapacity" class="table-chip-cap">{{ tbl.seatingCapacity }} мест</span>
                  </label>
                </div>
                <div v-else class="push-warn-box">
                  <i class="fas fa-exclamation-circle"></i>
                  <span>В этом зале iiko не найдено столов. Выберите другой зал или обновите схему из iiko.</span>
                </div>
              </div>

              <!-- Комментарий для iikoFront -->
              <div class="push-field">
                <label for="iiko-push-comment">Комментарий для кассы iikoFront</label>
                <textarea
                  id="iiko-push-comment"
                  v-model="commentText"
                  rows="4"
                  maxlength="500"
                  placeholder="Мероприятие, сумма, предоплата, пожелания гостя..."
                ></textarea>
                <span class="field-hint">
                  Сумма и предоплата передаются в комментарии (резерв без предзаказа блюд). После отправки заявку можно свободно редактировать в mEvent.
                </span>
              </div>

              <!-- Напоминание -->
              <label class="push-checkbox-row">
                <input type="checkbox" v-model="shouldRemind" />
                <span>Напомнить персоналу в iikoFront заранее о подготовке стола</span>
              </label>

              <div v-if="errorText" class="push-error-box">
                <i class="fas fa-exclamation-circle"></i>
                <span>{{ errorText }}</span>
              </div>

              <div class="iiko-push-footer">
                <button type="button" class="push-btn secondary" :disabled="submitting" @click="handleClose">
                  Отмена
                </button>
                <button
                  type="submit"
                  class="push-btn primary"
                  :disabled="submitting || !canSubmit"
                >
                  <i :class="submitting ? 'fas fa-spinner fa-spin' : 'fas fa-paper-plane'"></i>
                  <span>{{ submitting ? 'Отправка в iiko...' : 'Отправить в iiko' }}</span>
                </button>
              </div>
            </form>

            <!-- Кнопка закрытия после успешной отправки -->
            <div v-else class="iiko-push-footer">
              <div v-if="errorText" class="push-error-box full-w">
                <i class="fas fa-exclamation-circle"></i>
                <span>{{ errorText }}</span>
              </div>
              <button type="button" class="push-btn primary" @click="handleClose">
                Готово
              </button>
            </div>
          </template>
        </div>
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
  booking: {
    type: Object,
    default: null,
  },
})

const emit = defineEmits(['close', 'pushed'])

const loadingOptions = ref(false)
const refreshingSections = ref(false)
const submitting = ref(false)
const checkingStatus = ref(false)
const errorText = ref('')

const options = ref(null)
const selectedTerminalGroupId = ref('')
const selectedSectionId = ref('')
const selectedTableIds = ref([])
const commentText = ref('')
const shouldRemind = ref(true)
const pushedResult = ref(null)

const terminalGroups = computed(() => options.value?.terminal_groups || [])
const allSections = computed(() => options.value?.sections || [])

const selectedTerminalObj = computed(() => {
  if (!selectedTerminalGroupId.value) return terminalGroups.value[0] || null
  return terminalGroups.value.find((tg) => tg.id === selectedTerminalGroupId.value) || null
})

const selectedTerminalStatus = computed(() => {
  if (selectedTerminalObj.value && typeof selectedTerminalObj.value.isAlive === 'boolean') {
    return selectedTerminalObj.value.isAlive
  }
  return options.value?.default_terminal_is_alive ?? null
})

const filteredSections = computed(() => {
  if (!selectedTerminalGroupId.value) return allSections.value
  const matching = allSections.value.filter(
    (s) => !s.terminalGroupId || s.terminalGroupId === selectedTerminalGroupId.value
  )
  return matching.length ? matching : allSections.value
})

const currentSection = computed(() => {
  return filteredSections.value.find((s) => s.id === selectedSectionId.value) || null
})

const currentSectionTables = computed(() => currentSection.value?.tables || [])

const currentExternalId = computed(() => {
  if (pushedResult.value?.booking) {
    return pushedResult.value.booking.external_id || ''
  }
  return options.value?.external_id || props.booking?.external_id || ''
})

const currentIikoStatus = computed(() => {
  if (pushedResult.value?.iiko_status) return pushedResult.value.iiko_status
  return options.value?.iiko_status || props.booking?.iiko_status || ''
})

const statusMessage = computed(() => {
  if (pushedResult.value?.message) return pushedResult.value.message
  if (currentIikoStatus.value === 'InProgress') {
    return 'Заявка отправлена в очередь iikoCloud и ожидает подтверждения от кассы iikoFront.'
  }
  return 'Заявка уже привязана к серверу iikoCloud.'
})

const statusBoxClass = computed(() => {
  const st = pushedResult.value?.creation_status || currentIikoStatus.value
  if (st === 'Error') return 'error'
  if (st === 'InProgress') return 'warning'
  return 'success'
})

const statusIconClass = computed(() => {
  const st = pushedResult.value?.creation_status || currentIikoStatus.value
  if (st === 'Error') return 'fas fa-exclamation-triangle'
  if (st === 'InProgress') return 'fas fa-clock'
  return 'fas fa-check-circle'
})

const canSubmit = computed(() => {
  return Boolean(
    options.value?.configured &&
      selectedTableIds.value.length > 0 &&
      !currentExternalId.value
  )
})

const formatDate = (dateStr) => {
  if (!dateStr) return '—'
  const parts = String(dateStr).split('-')
  return parts.length === 3 ? `${parts[2]}.${parts[1]}.${parts[0]}` : dateStr
}

const formatTime = (timeStr) => {
  if (!timeStr) return '—'
  return String(timeStr).slice(0, 5)
}

const formatTableLabel = (tbl) => {
  const name = (tbl.name || '').trim()
  const num = tbl.number
  if (name && num !== null && num !== undefined && !name.includes(String(num))) {
    return `${name} (№${num})`
  }
  if (name) return name
  if (num !== null && num !== undefined) return `Стол №${num}`
  return `Стол ${String(tbl.id || '').slice(0, 6)}`
}

const applyOptions = (data) => {
  options.value = data
  selectedTerminalGroupId.value = data.default_terminal_group_id || ''
  selectedSectionId.value = data.default_section_id || ''
  selectedTableIds.value = Array.isArray(data.default_table_ids) ? [...data.default_table_ids] : []
  commentText.value = data.default_comment || ''
  shouldRemind.value = data.default_should_remind !== false

  // Если default_section_id не совпал с отфильтрованным списком, выбираем первую доступную секцию
  if (
    filteredSections.value.length &&
    !filteredSections.value.some((s) => s.id === selectedSectionId.value)
  ) {
    selectedSectionId.value = filteredSections.value[0].id
  }
}

const loadOptions = async () => {
  if (!props.booking?.id) return
  loadingOptions.value = true
  errorText.value = ''
  pushedResult.value = null
  try {
    const data = await iikoApi.getPushOptions(props.booking.id)
    applyOptions(data)
  } catch (err) {
    errorText.value =
      err?.response?.data?.error ||
      err?.response?.data?.detail ||
      'Не удалось загрузить параметры отправки в iikoCloud.'
  } finally {
    loadingOptions.value = false
  }
}

watch(
  () => [props.show, props.booking?.id],
  ([visible]) => {
    if (visible && props.booking?.id) {
      loadOptions()
    }
  },
  { immediate: true }
)

const onTerminalChange = () => {
  errorText.value = ''
  if (filteredSections.value.length) {
    selectedSectionId.value = filteredSections.value[0].id
    onSectionChange()
  } else {
    selectedSectionId.value = ''
    selectedTableIds.value = []
  }
}

const onSectionChange = () => {
  errorText.value = ''
  const tables = currentSectionTables.value
  if (tables.length === 1) {
    selectedTableIds.value = [tables[0].id]
  } else {
    // Оставляем только столы, входящие в текущий зал
    const allowed = new Set(tables.map((t) => t.id))
    selectedTableIds.value = selectedTableIds.value.filter((id) => allowed.has(id))
  }
}

const handleRefreshSections = async () => {
  const cafeId = options.value?.cafe_id || props.booking?.cafe?.id
  if (!cafeId || refreshingSections.value) return
  refreshingSections.value = true
  errorText.value = ''
  try {
    await iikoApi.refreshSections(cafeId)
    await loadOptions()
  } catch (err) {
    errorText.value =
      err?.response?.data?.error ||
      err?.response?.data?.detail ||
      'Не удалось обновить список залов и столов из iikoCloud.'
  } finally {
    refreshingSections.value = false
  }
}

const handleSubmit = async () => {
  if (!props.booking?.id || submitting.value) return
  if (!selectedTableIds.value.length) {
    errorText.value = 'Выберите хотя бы один стол iiko.'
    return
  }

  submitting.value = true
  errorText.value = ''
  try {
    const res = await iikoApi.pushBookingToIiko(props.booking.id, {
      terminal_group_id: selectedTerminalGroupId.value || null,
      table_ids: selectedTableIds.value,
      comment: commentText.value,
      should_remind: shouldRemind.value,
    })
    pushedResult.value = res
    if (options.value) {
      options.value.already_pushed = Boolean(res.booking?.external_id)
      options.value.external_id = res.booking?.external_id || ''
      options.value.iiko_status = res.iiko_status || ''
    }
    emit('pushed', res)
  } catch (err) {
    errorText.value =
      err?.response?.data?.error ||
      err?.response?.data?.detail ||
      'Не удалось отправить банкет в iikoCloud.'
  } finally {
    submitting.value = false
  }
}

const handleCheckStatus = async () => {
  if (!props.booking?.id || checkingStatus.value) return
  checkingStatus.value = true
  errorText.value = ''
  try {
    const res = await iikoApi.checkPushedBookingStatus(props.booking.id)
    pushedResult.value = res
    if (options.value) {
      options.value.already_pushed = Boolean(res.booking?.external_id)
      options.value.external_id = res.booking?.external_id || ''
      options.value.iiko_status = res.iiko_status || ''
    }
    emit('pushed', res)
  } catch (err) {
    errorText.value =
      err?.response?.data?.error ||
      err?.response?.data?.detail ||
      'Не удалось проверить статус в iikoCloud.'
  } finally {
    checkingStatus.value = false
  }
}

const handleClose = () => {
  if (submitting.value) return
  emit('close')
}
</script>

<style scoped>
.iiko-push-overlay {
  position: fixed;
  inset: 0;
  z-index: 1250;
  background: var(--overlay-bg, rgba(15, 23, 42, 0.58));
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
}

.iiko-push-modal {
  width: 100%;
  max-width: 560px;
  max-height: 92vh;
  overflow-y: auto;
  background: var(--bg-surface);
  color: var(--text-primary);
  border: 1px solid var(--border-color);
  border-radius: 16px;
  box-shadow: var(--shadow-lg, 0 20px 50px rgba(0, 0, 0, 0.25));
}

.iiko-push-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  padding: 1.1rem 1.3rem;
  border-bottom: 1px solid var(--border-color);
  background: var(--bg-surface-muted);
}

.iiko-push-header h3 {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 0.55rem;
  font-size: 1.05rem;
  font-weight: 700;
  color: var(--text-primary);
}

.iiko-push-header h3 i {
  color: var(--accent);
}

.iiko-push-subtitle {
  margin: 0.25rem 0 0;
  font-size: 0.82rem;
  color: var(--text-secondary);
}

.iiko-push-close {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface);
  color: var(--text-secondary);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s ease;
}

.iiko-push-close:hover:not(:disabled) {
  color: var(--text-primary);
  border-color: var(--accent);
}

.iiko-push-body {
  padding: 1.2rem 1.3rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.push-summary-card {
  padding: 0.85rem 1rem;
  border-radius: 12px;
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}

.push-summary-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.push-summary-top strong {
  font-size: 0.96rem;
  color: var(--text-primary);
}

.push-summary-date {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--accent);
}

.push-summary-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem 0.95rem;
  font-size: 0.82rem;
  color: var(--text-secondary);
}

.push-summary-meta span {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.push-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.6rem;
  padding: 1.5rem 0;
  color: var(--text-secondary);
  font-size: 0.9rem;
}

.push-form {
  display: flex;
  flex-direction: column;
  gap: 0.95rem;
}

.push-field {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}

.push-field-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.push-field label {
  font-size: 0.83rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.push-field .req {
  color: var(--danger, #dc2626);
}

.push-refresh-link {
  background: none;
  border: none;
  padding: 0;
  color: var(--accent);
  font-size: 0.8rem;
  font-weight: 600;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
}

.push-refresh-link:hover:not(:disabled) {
  text-decoration: underline;
}

.push-field select,
.push-field textarea {
  width: 100%;
  padding: 0.62rem 0.78rem;
  border-radius: 10px;
  border: 1px solid var(--border-color);
  background: var(--bg-input, var(--bg-surface));
  color: var(--text-primary);
  font-size: 0.9rem;
  font-family: inherit;
  box-sizing: border-box;
}

.push-field textarea {
  resize: vertical;
  min-height: 84px;
}

.push-field select:focus,
.push-field textarea:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft, rgba(59, 130, 246, 0.14));
}

.field-hint {
  font-size: 0.76rem;
  color: var(--text-muted, var(--text-secondary));
  line-height: 1.35;
}

.tables-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(145px, 1fr));
  gap: 0.5rem;
  max-height: 180px;
  overflow-y: auto;
  padding: 0.25rem 0.1rem;
}

.table-chip {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  padding: 0.55rem 0.7rem;
  border-radius: 10px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface-muted);
  cursor: pointer;
  transition: all 0.15s ease;
  user-select: none;
}

.table-chip input {
  display: none;
}

.table-chip:hover {
  border-color: var(--accent);
}

.table-chip.selected {
  border-color: var(--accent);
  background: var(--accent-soft, rgba(59, 130, 246, 0.14));
  box-shadow: 0 0 0 1px var(--accent);
}

.table-chip-name {
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--text-primary);
}

.table-chip-cap {
  font-size: 0.74rem;
  color: var(--text-secondary);
}

.push-checkbox-row {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  font-size: 0.86rem;
  color: var(--text-primary);
  cursor: pointer;
}

.push-checkbox-row input {
  width: 16px;
  height: 16px;
  accent-color: var(--accent);
}

.push-error-box,
.push-warn-box,
.push-status-panel {
  display: flex;
  align-items: flex-start;
  gap: 0.6rem;
  padding: 0.75rem 0.9rem;
  border-radius: 10px;
  font-size: 0.85rem;
  line-height: 1.4;
}

.push-error-box {
  background: var(--danger-soft, rgba(239, 68, 68, 0.12));
  color: var(--danger, #dc2626);
  border: 1px solid rgba(239, 68, 68, 0.25);
}

.push-warn-box {
  background: var(--warning-soft, rgba(245, 158, 11, 0.12));
  color: var(--warning, #d97706);
  border: 1px solid rgba(245, 158, 11, 0.25);
}

.single-terminal-line {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.55rem 0.78rem;
  border-radius: 10px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface-muted);
  font-size: 0.88rem;
  font-weight: 600;
  color: var(--text-primary);
}

.tg-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  padding: 0.14rem 0.55rem;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 700;
}

.tg-status-pill .tg-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
}

.tg-status-pill.online {
  background: var(--success-soft, rgba(16, 185, 129, 0.15));
  color: var(--success, #059669);
}

.tg-status-pill.offline {
  background: var(--danger-soft, rgba(239, 68, 68, 0.15));
  color: var(--danger, #dc2626);
}

.push-offline-box {
  display: flex;
  align-items: flex-start;
  gap: 0.55rem;
  margin-top: 0.25rem;
  padding: 0.7rem 0.85rem;
  border-radius: 10px;
  background: var(--danger-soft, rgba(239, 68, 68, 0.11));
  border: 1px solid rgba(239, 68, 68, 0.28);
  color: var(--danger, #dc2626);
  font-size: 0.82rem;
  line-height: 1.4;
}

.push-status-panel {
  flex-direction: column;
  gap: 0.7rem;
}

.push-status-panel.success {
  background: var(--success-soft, rgba(16, 185, 129, 0.12));
  color: var(--success, #059669);
  border: 1px solid rgba(16, 185, 129, 0.28);
}

.push-status-panel.warning {
  background: var(--warning-soft, rgba(245, 158, 11, 0.12));
  color: var(--warning, #d97706);
  border: 1px solid rgba(245, 158, 11, 0.28);
}

.push-status-panel.error {
  background: var(--danger-soft, rgba(239, 68, 68, 0.12));
  color: var(--danger, #dc2626);
  border: 1px solid rgba(239, 68, 68, 0.28);
}

.push-status-row {
  display: flex;
  align-items: flex-start;
  gap: 0.6rem;
}

.push-status-row i {
  font-size: 1.05rem;
  margin-top: 0.1rem;
}

.push-status-title {
  font-weight: 600;
}

.push-status-id {
  margin-top: 0.25rem;
  font-size: 0.78rem;
  opacity: 0.9;
  word-break: break-all;
}

.push-status-actions {
  display: flex;
  justify-content: flex-end;
  width: 100%;
}

.iiko-push-footer {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.6rem;
  padding-top: 0.5rem;
  border-top: 1px solid var(--border-color);
}

.full-w {
  width: 100%;
}

.push-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.45rem;
  padding: 0.6rem 1.05rem;
  border-radius: 10px;
  font-size: 0.88rem;
  font-weight: 600;
  cursor: pointer;
  border: 1px solid transparent;
  transition: all 0.15s ease;
}

.push-btn.sm {
  padding: 0.45rem 0.8rem;
  font-size: 0.8rem;
}

.push-btn.secondary {
  background: var(--bg-surface-muted);
  color: var(--text-primary);
  border-color: var(--border-color);
}

.push-btn.secondary:hover:not(:disabled) {
  border-color: var(--accent);
}

.push-btn.primary {
  background: var(--accent);
  color: #ffffff;
}

.push-btn.primary:hover:not(:disabled) {
  filter: brightness(1.06);
}

.push-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
</style>
