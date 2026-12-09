<template>
  <div v-if="cafeId && iikoEnabled" class="iiko-policy-toggle">
    <label class="policy-label" :title="allowEdit ? 'Редактирование заявок из iiko разрешено' : 'Заявки из iiko защищены от редактирования'">
      <input
        type="checkbox"
        :checked="allowEdit"
        :disabled="saving"
        @change="onToggle($event.target.checked)"
      />
      <span>
        <i :class="allowEdit ? 'fas fa-unlock' : 'fas fa-lock'"></i>
        Редактирование заявок iiko
      </span>
    </label>
  </div>
</template>

<script>
import { ref } from 'vue'
import { iikoApi } from './iikoApi'

export default {
  name: 'IikoEditPolicyToggle',
  props: {
    cafeId: {
      type: Number,
      default: null,
    },
    iikoEnabled: {
      type: Boolean,
      default: false,
    },
    allowEdit: {
      type: Boolean,
      default: false,
    },
  },
  emits: ['updated', 'error'],
  setup(props, { emit }) {
    const saving = ref(false)

    const onToggle = async (nextVal) => {
      if (!props.cafeId) return
      saving.value = true
      try {
        const res = await iikoApi.updateEditPolicy(props.cafeId, nextVal)
        emit('updated', Boolean(res.allow_edit_imported))
      } catch (err) {
        emit('error', err.response?.data?.error || 'Не удалось изменить право редактирования заявок iiko')
      } finally {
        saving.value = false
      }
    }

    return { saving, onToggle }
  },
}
</script>

<style scoped>
.iiko-policy-toggle {
  display: inline-flex;
  align-items: center;
  background: #f1f5f9;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  padding: 6px 10px;
}

.policy-label {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  font-size: 0.86rem;
  color: #1e293b;
  font-weight: 500;
  margin: 0;
}

.policy-label input[type='checkbox'] {
  width: 16px;
  height: 16px;
  cursor: pointer;
}
</style>
