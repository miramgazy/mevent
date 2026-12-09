<template>
  <button
    type="button"
    class="theme-toggle-btn"
    :class="[variant, { dark: isDark }]"
    @click="toggleTheme"
    :title="isDark ? 'Переключить на светлую тему' : 'Переключить на тёмную тему'"
    :aria-label="isDark ? 'Переключить на светлую тему' : 'Переключить на тёмную тему'"
  >
    <span class="theme-icon-wrap">
      <i :class="isDark ? 'fas fa-sun' : 'fas fa-moon'"></i>
    </span>
    <span v-if="showLabel" class="theme-label">
      {{ isDark ? 'Светлая' : 'Тёмная' }}
    </span>
  </button>
</template>

<script setup>
import { useTheme } from '../composables/useTheme'

defineProps({
  variant: {
    type: String,
    default: 'navbar',
  },
  showLabel: {
    type: Boolean,
    default: false,
  },
})

const { isDark, toggleTheme } = useTheme()
</script>

<style scoped>
.theme-toggle-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.45rem;
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
  color: var(--text-primary);
  border-radius: 999px;
  padding: 0.42rem 0.72rem;
  font-size: 0.85rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
  line-height: 1;
}

.theme-toggle-btn:hover {
  border-color: var(--accent);
  background: var(--accent-soft);
  color: var(--accent-text);
  transform: translateY(-1px);
}

.theme-toggle-btn.floating {
  padding: 0.55rem 0.9rem;
  background: var(--bg-surface);
  box-shadow: var(--shadow-md);
}

.theme-icon-wrap {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  font-size: 0.92rem;
}

.theme-toggle-btn.dark .theme-icon-wrap {
  color: #fbbf24;
}

.theme-toggle-btn:not(.dark) .theme-icon-wrap {
  color: var(--accent);
}

.theme-label {
  white-space: nowrap;
}
</style>
