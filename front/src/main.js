import { createApp } from 'vue'
import App from './App.vue'
import { createPinia } from 'pinia'
import router from './router'
import '@fortawesome/fontawesome-free/css/all.css'
import axios from './plugins/axios'
import i18n from './plugins/i18n'
import './assets/theme.css'
import './assets/main.css'
import maskPlugin from './plugins/mask'
import { useTheme } from './composables/useTheme'

// Инициализируем тему сразу при старте
useTheme()

const app = createApp(App)

app.config.globalProperties.$axios = axios
app.use(createPinia())
app.use(router)
app.use(i18n)
app.use(maskPlugin)
app.mount('#app')
