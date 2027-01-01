import api from './api'

const transcriptService = {
  async getByRecording(recordingId) {
    const response = await api.get(`/recordings/${recordingId}/transcription`)
    return response.data
  },

  async transcribe(recordingId) {
    const response = await api.post(`/recordings/${recordingId}/transcribe`)
    return response.data
  },

  async retry(recordingId) {
    const response = await api.post(`/recordings/${recordingId}/transcribe/retry`)
    return response.data
  },

  async update(transcriptId, correctedText) {
    const response = await api.put(`/transcripts/${transcriptId}`, {
      corrected_text: correctedText,
    })
    return response.data
  },
}

export default transcriptService
