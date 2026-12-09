import axios from '../../plugins/axios'

export const iikoApi = {
  async getModuleStatus() {
    try {
      const { data } = await axios.get('/api/iiko/status/')
      return Boolean(data?.enabled)
    } catch {
      return false
    }
  },

  async getConfig(cafeId) {
    const { data } = await axios.get(`/api/iiko/cafes/${cafeId}/config/`)
    return data
  },

  async saveConfig(cafeId, payload) {
    const { data } = await axios.put(`/api/iiko/cafes/${cafeId}/config/`, payload)
    return data
  },

  async discover(cafeId, payload) {
    const { data } = await axios.post(`/api/iiko/cafes/${cafeId}/discover/`, payload)
    return data
  },

  async registerWebhook(cafeId, payload = {}) {
    const { data } = await axios.post(`/api/iiko/cafes/${cafeId}/register-webhook/`, payload)
    return data
  },

  async triggerSync(cafeId, daysAhead = 90) {
    const { data } = await axios.post(`/api/iiko/cafes/${cafeId}/sync/`, { days_ahead: daysAhead })
    return data
  },

  async getEvents(cafeId) {
    const { data } = await axios.get(`/api/iiko/cafes/${cafeId}/events/`)
    return data
  },

  async updateEditPolicy(cafeId, allowEditImported) {
    const { data } = await axios.patch(`/api/iiko/cafes/${cafeId}/edit-policy/`, {
      allow_edit_imported: allowEditImported,
    })
    return data
  },
}
