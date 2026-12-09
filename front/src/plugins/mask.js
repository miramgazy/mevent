function applyMask(rawValue, maskPattern) {
  if (!maskPattern) return rawValue
  const digits = String(rawValue || '').replace(/\D/g, '')
  if (!digits) return ''

  let normalized = digits
  // Поддержка масок вида "+7 ### ### ## ##": не дублируем ведущую 7/8
  const prefixMatch = maskPattern.match(/^\+?(\d)/)
  if (prefixMatch) {
    const prefixDigit = prefixMatch[1]
    if (normalized.startsWith('8') && prefixDigit === '7') {
      normalized = '7' + normalized.slice(1)
    }
    if (normalized.startsWith(prefixDigit)) {
      normalized = normalized.slice(prefixDigit.length)
    }
  }

  let result = ''
  let digitIndex = 0
  for (let i = 0; i < maskPattern.length; i++) {
    const ch = maskPattern[i]
    if (ch === '#') {
      if (digitIndex < normalized.length) {
        result += normalized[digitIndex++]
      } else {
        break
      }
    } else {
      if (digitIndex < normalized.length || i < 2) {
        result += ch
      } else {
        break
      }
    }
  }
  return result
}

const maskDirective = {
  mounted(el, binding) {
    const input = el.tagName === 'INPUT' ? el : el.querySelector('input')
    if (!input) return

    const onInput = (event) => {
      const pattern = typeof binding.value === 'string' ? binding.value : ''
      const formatted = applyMask(event.target.value, pattern)
      if (formatted !== event.target.value) {
        event.target.value = formatted
        event.target.dispatchEvent(new Event('input', { bubbles: true }))
      }
    }

    input._meventMaskHandler = onInput
    input.addEventListener('input', onInput)
  },
  unmounted(el) {
    const input = el.tagName === 'INPUT' ? el : el.querySelector('input')
    if (input && input._meventMaskHandler) {
      input.removeEventListener('input', input._meventMaskHandler)
      delete input._meventMaskHandler
    }
  },
}

export default {
  install(app) {
    app.directive('mask', maskDirective)
  },
}
