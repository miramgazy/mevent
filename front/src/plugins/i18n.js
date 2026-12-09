import { createI18n } from 'vue-i18n'

const datetimeFormats = {
  'ru': {
    short: {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    },
    long: {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      weekday: 'long',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false
    },
    month: {
      month: 'long',
      year: 'numeric'
    },
    monthDay: {
      month: 'long',
      day: 'numeric'
    },
    weekday: {
      weekday: 'long'
    }
  }
}

const i18n = createI18n({
  locale: 'ru',
  fallbackLocale: 'ru',
  datetimeFormats,
  legacy: false
})

export default i18n 