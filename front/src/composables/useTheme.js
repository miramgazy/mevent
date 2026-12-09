import { ref, computed } from 'vue'

const STORAGE_KEY = 'mevent-theme'

function getInitialTheme() {
  if (typeof document !== 'undefined') {
    const attr = document.documentElement.getAttribute('data-theme')
    if (attr === 'dark' || attr === 'light') return attr
  }
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'dark' || saved === 'light') return saved
  } catch {
    // ignore storage errors
  }
  if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches) {
    return 'dark'
  }
  return 'light'
}

const currentTheme = ref(getInitialTheme())

function applyTheme(next) {
  currentTheme.value = next
  if (typeof document !== 'undefined') {
    document.documentElement.setAttribute('data-theme', next)
  }
  try {
    localStorage.setItem(STORAGE_KEY, next)
  } catch {
    // ignore storage errors
  }
}

applyTheme(currentTheme.value)

export function useTheme() {
  const isDark = computed(() => currentTheme.value === 'dark')

  const toggleTheme = () => {
    applyTheme(currentTheme.value === 'dark' ? 'light' : 'dark')
  }

  const setTheme = (mode) => {
    if (mode === 'dark' || mode === 'light') {
      applyTheme(mode)
    }
  }

  return {
    theme: currentTheme,
    isDark,
    toggleTheme,
    setTheme,
  }
}
