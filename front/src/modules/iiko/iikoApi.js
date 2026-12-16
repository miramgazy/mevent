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

  async refreshSections(cafeId) {
    const { data } = await axios.post(`/api/iiko/cafes/${cafeId}/refresh-sections/`)
    return data
  },

  async getTerminalStatus(cafeId) {
    const { data } = await axios.get(`/api/iiko/cafes/${cafeId}/terminal-status/`)
    return data
  },

  async registerWebhook(cafeId, payload = {}) {
    const { data } = await axios.post(`/api/iiko/cafes/${cafeId}/register-webhook/`, payload)
    return data
  },

  async triggerSync(cafeId, options = {}) {
    const payload = typeof options === 'number' ? { days_ahead: options } : options
    const { data } = await axios.post(`/api/iiko/cafes/${cafeId}/sync/`, payload)
    return data
  },

  async getSchedule(cafeId) {
    const { data } = await axios.get(`/api/iiko/cafes/${cafeId}/schedule/`)
    return data
  },

  async saveSchedule(cafeId, payload) {
    const { data } = await axios.put(`/api/iiko/cafes/${cafeId}/schedule/`, payload)
    return data
  },

  async getSyncRuns(cafeId, limit = 25) {
    const { data } = await axios.get(`/api/iiko/cafes/${cafeId}/sync-runs/`, {
      params: { limit },
    })
    return data
  },

  async getHalls(cafeId) {
    const { data } = await axios.get(`/api/cafes/${cafeId}/halls/`)
    return data
  },

  async createHall(cafeId, payload) {
    const { data } = await axios.post(`/api/cafes/${cafeId}/halls/`, payload)
    return data
  },

  async updateHall(cafeId, hallId, payload) {
    const { data } = await axios.put(`/api/cafes/${cafeId}/halls/${hallId}/`, payload)
    return data
  },

  async deleteHall(cafeId, hallId) {
    await axios.delete(`/api/cafes/${cafeId}/halls/${hallId}/`)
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

  async getPushOptions(bookingId) {
    const { data } = await axios.get(`/api/iiko/bookings/${bookingId}/push-options/`)
    return data
  },

  async pushBookingToIiko(bookingId, payload) {
    const { data } = await axios.post(`/api/iiko/bookings/${bookingId}/push/`, payload)
    return data
  },

  async checkPushedBookingStatus(bookingId) {
    const { data } = await axios.post(`/api/iiko/bookings/${bookingId}/check-status/`)
    return data
  },
}
