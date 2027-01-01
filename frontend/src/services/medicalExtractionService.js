import api from './api'

const medicalExtractionService = {
  async getByConsultation(consultationId) {
    const response = await api.get(`/consultations/${consultationId}/medical-extraction`)
    return response.data
  },

  async extract(consultationId) {
    const response = await api.post(
      `/consultations/${consultationId}/extract-medical-info`,
    )
    return response.data
  },

  async update(extractionId, correctedData) {
    const response = await api.put(`/medical-extractions/${extractionId}`, {
      corrected_data: correctedData,
    })
    return response.data
  },
}

export default medicalExtractionService
