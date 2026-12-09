<template>
  <div v-if="items && items.length" class="booking-items-block">
    <h4 class="items-title">
      <i class="fas fa-utensils"></i>
      Состав блюд ({{ items.length }})
    </h4>
    <div class="items-table-wrapper">
      <table class="items-table">
        <thead>
          <tr>
            <th>Блюдо</th>
            <th class="num">Кол-во</th>
            <th class="num">Цена</th>
            <th class="num">Сумма</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in items" :key="item.id || item.external_item_id || item.name">
            <td>
              <div class="item-name">{{ item.name }}</div>
              <div v-if="item.modifiers && item.modifiers.length" class="item-mods">
                + {{ item.modifiers.map((m) => m.name).join(', ') }}
              </div>
              <div v-if="item.comment" class="item-comment">{{ item.comment }}</div>
            </td>
            <td class="num">{{ formatQty(item.quantity) }}</td>
            <td class="num">{{ formatPrice(item.price) }}</td>
            <td class="num">{{ formatPrice(item.total_sum) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script>
export default {
  name: 'BookingItemsBlock',
  props: {
    items: {
      type: Array,
      default: () => [],
    },
  },
  methods: {
    formatPrice(val) {
      return `${Number(val || 0).toLocaleString()} ₸`
    },
    formatQty(val) {
      const n = Number(val || 0)
      return Number.isInteger(n) ? String(n) : n.toFixed(2)
    },
  },
}
</script>

<style scoped>
.booking-items-block {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #e2e8f0;
}

.items-title {
  margin: 0 0 8px 0;
  font-size: 0.92rem;
  color: #1e293b;
  display: flex;
  align-items: center;
  gap: 6px;
}

.items-table-wrapper {
  overflow-x: auto;
}

.items-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.84rem;
  background: #fff;
  border-radius: 6px;
  overflow: hidden;
}

.items-table th,
.items-table td {
  padding: 6px 8px;
  border-bottom: 1px solid #edf2f7;
  text-align: left;
  vertical-align: top;
}

.items-table th {
  background: #f1f5f9;
  color: #334155;
  font-weight: 600;
}

.items-table .num {
  text-align: right;
  white-space: nowrap;
}

.item-name {
  font-weight: 500;
  color: #1e293b;
}

.item-mods,
.item-comment {
  font-size: 0.76rem;
  color: #64748b;
  margin-top: 2px;
}
</style>
