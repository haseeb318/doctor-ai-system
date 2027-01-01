import api from './api'

const clinicalNoteService = {
  async list({ consultationId, status, skip = 0, limit = 20 } = {}) {
    const params = { skip, limit }
    if (consultationId) params.consultation_id = consultationId
    if (status) params.status = status
    const response = await api.get('/clinical-notes', { params })
    return response.data
  },

  async getById(id) {
    const response = await api.get(`/clinical-notes/${id}`)
    return response.data
  },

  async create(payload) {
    const response = await api.post('/clinical-notes', payload)
    return response.data
  },

  async update(id, payload) {
    const response = await api.put(`/clinical-notes/${id}`, payload)
    return response.data
  },

  async approve(id) {
    const response = await api.post(`/clinical-notes/${id}/approve`)
    return response.data
  },

  async generateSoap(consultationId) {
    const response = await api.post(`/consultations/${consultationId}/generate-soap`)
    return response.data
  },

  async getSoapByConsultation(consultationId) {
    const response = await api.get(`/consultations/${consultationId}/soap-note`)
    return response.data
  },

  async regenerateSoap(noteId) {
    const response = await api.post(`/soap-notes/${noteId}/regenerate`)
    return response.data
  },

  async downloadPdf(id) {
    const response = await api.get(`/clinical-notes/${id}/pdf`, {
      responseType: 'blob',
    })
    return response.data
  },
}

export default clinicalNoteService
