<template>
  <div v-if="show" class="modal-overlay" @click="closeModal">
    <div class="modal-content wide-modal" @click.stop>
      <div class="modal-header">
        <h3>
          Событие на {{ formatEventDate(booking?.date) }} — {{ booking?.event_name || 'Без названия' }}
        </h3>
        <button class="close-button" @click="closeModal">&times;</button>
      </div>
      <div class="modal-body" style="padding:24px 0 0 0;">
        <!-- История пополнений -->
        <div class="prepayment-history-block" v-if="booking?.prepayment_history?.length">
          <h4>История пополнений</h4>
          <div class="prepayment-history-table-wrapper">
            <table class="prepayment-history-table">
              <thead>
                <tr>
                  <th>Дата</th>
                  <th>Сумма</th>
                  <th>Ассистент</th>
                  <th>Комментарий</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in booking.prepayment_history" :key="item.id">
                  <td>{{ formatDateTime(item.created_at) }}</td>
                  <td>
                    {{ formatPrice(item.amount) }}
                    <span v-if="item.payment_type" style="display:block;font-size:0.75rem;color:#64748b;">
                      {{ item.payment_type }}
                    </span>
                  </td>
                  <td>{{ item.assistant_name || '—' }}</td>
                  <td>{{ item.comment || '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        <div v-else class="prepayment-history-empty">
          История пополнений пуста
        </div>
        <!-- Форма внесения -->
        <label style="display:block;margin-top:18px;">Сумма, которую клиент вносит сейчас:
          <input v-model.number="amount" type="number" min="0" style="width:100%;margin-top:8px;" />
        </label>
        <label style="margin-top:14px;display:block;">
          Комментарий (опционально):
          <textarea v-model="comment" style="width:100%;margin-top:4px;resize:vertical;min-height:40px;"></textarea>
        </label>
      </div>
      <div style="display:flex;justify-content:flex-end;gap:12px;margin-top:28px;">
        <button class="modal-button cancel" @click="closeModal">Отмена</button>
        <button class="modal-button confirm" @click="submit" :disabled="loading">Сохранить</button>
      </div>
      <div v-if="errorMessage" class="error" style="margin-top:12px;">{{ errorMessage }}</div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import axios from '../plugins/axios'

const props = defineProps({
  show: Boolean,
  booking: Object,
  loading: Boolean,
  error: String
})
const emit = defineEmits(['close', 'success'])

const amount = ref(0)
const comment = ref('')
const errorMessage = ref('')

watch(() => props.show, (val) => {
  if (val) {
    amount.value = 0
    comment.value = ''
    errorMessage.value = ''
  }
})

function formatDateTime(dt) {
  if (!dt) return '';
  const d = new Date(dt);
  return d.toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', year: '2-digit', hour: '2-digit', minute: '2-digit' });
}
function formatPrice(val) {
  return `${Number(val).toLocaleString()} ₸`;
}
function formatEventDate(date) {
  if (!date) return '';
  const [y, m, d] = date.split('-');
  return `${d}.${m}.${y}`;
}

const submit = async () => {
  if (!props.booking) return
  if (amount.value < 0) {
    errorMessage.value = 'Сумма не может быть отрицательной'
    return
  }
  if (amount.value === 0) {
    errorMessage.value = 'Введите сумму пополнения'
    return
  }
  errorMessage.value = ''
  try {
    await axios.post('/api/prepayment-history/', {
      booking: props.booking.id,
      amount: amount.value,
      comment: comment.value
    })
    emit('success')
    closeModal()
  } catch (e) {
    errorMessage.value = e.response?.data?.detail || e.response?.data?.error || 'Ошибка при пополнении предоплаты'
  }
}

const closeModal = () => {
  errorMessage.value = ''
  emit('close')
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  inset: 0;
  background: var(--bg-overlay);
  backdrop-filter: blur(4px);
  z-index: 1100;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
}
.modal-content {
  background: var(--bg-surface);
  color: var(--text-primary);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-lg);
  padding: 1.5rem;
  position: relative;
  min-width: 320px;
  max-width: 95vw;
  max-height: 90vh;
  overflow-y: auto;
}
.wide-modal {
  max-width: 560px;
  width: 100%;
}
.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 0.9rem;
  margin-bottom: 0.5rem;
  border-bottom: 1px solid var(--border-color);
  padding-right: 2rem;
}
.modal-header h3 {
  margin: 0;
  font-size: 1.1rem;
  color: var(--text-primary);
}
.close-button {
  background: transparent;
  border: none;
  font-size: 1.5rem;
  cursor: pointer;
  color: var(--text-muted);
  position: absolute;
  top: 1rem;
  right: 1rem;
  padding: 0.2rem 0.45rem;
  border-radius: 6px;
}
.close-button:hover {
  color: var(--text-primary);
  background: var(--bg-hover);
}
.modal-body label {
  font-size: 0.88rem;
  font-weight: 500;
  color: var(--text-secondary);
}
.modal-body input,
.modal-body textarea {
  padding: 0.65rem 0.8rem;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  background: var(--bg-input);
  color: var(--text-primary);
}
.modal-button {
  padding: 0.62rem 1.25rem;
  border-radius: var(--radius-sm);
  border: none;
  font-size: 0.9rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.18s ease;
}
.modal-button.cancel {
  background: var(--bg-surface-2);
  color: var(--text-secondary);
  border: 1px solid var(--border-strong);
}
.modal-button.cancel:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}
.modal-button.confirm {
  background: var(--accent);
  color: #ffffff;
}
.modal-button.confirm:hover:not(:disabled) {
  background: var(--accent-hover);
}
.error {
  color: var(--danger-text);
  background: var(--danger-soft);
  padding: 0.65rem 0.85rem;
  border-radius: var(--radius-sm);
  font-size: 0.88rem;
}
.prepayment-history-block {
  margin-bottom: 1rem;
  padding: 0.85rem;
  border-radius: var(--radius-sm);
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
}
.prepayment-history-block h4 {
  margin: 0 0 0.65rem;
  font-size: 0.92rem;
  color: var(--text-primary);
}
.prepayment-history-table-wrapper {
  overflow-x: auto;
}
.prepayment-history-table {
  width: 100%;
  font-size: 0.86rem;
  border-collapse: collapse;
  min-width: 400px;
  background: var(--bg-surface);
}
.prepayment-history-table th,
.prepayment-history-table td {
  border: 1px solid var(--border-color);
  padding: 0.45rem 0.65rem;
  text-align: left;
  color: var(--text-primary);
  word-break: break-word;
}
.prepayment-history-table th {
  background: var(--bg-surface-2);
  color: var(--text-muted);
  font-weight: 600;
  font-size: 0.78rem;
  text-transform: uppercase;
}
.prepayment-history-empty {
  color: var(--text-muted);
  font-size: 0.88rem;
  padding: 0.75rem;
  border-radius: var(--radius-sm);
  background: var(--bg-surface-2);
  text-align: center;
  margin-bottom: 0.75rem;
}
@media (max-width: 600px) {
  .modal-content.wide-modal {
    padding: 1.1rem;
  }
  .prepayment-history-table {
    font-size: 0.82rem;
    min-width: 300px;
  }
}
</style> 