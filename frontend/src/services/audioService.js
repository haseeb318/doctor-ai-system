import api from './api'

const configuredLimit = Number(import.meta.env.VITE_MAX_AUDIO_UPLOAD_MB)
export const MAX_AUDIO_UPLOAD_BYTES =
  Number.isFinite(configuredLimit) && configuredLimit > 0
    ? configuredLimit * 1024 * 1024
    : 50 * 1024 * 1024

const extensionTypes = {
  '.wav': 'audio/wav',
  '.mp3': 'audio/mpeg',
  '.m4a': 'audio/mp4',
  '.webm': 'audio/webm',
}

function detectedAudioType(header) {
  if (header.length >= 12 && header[0] === 0x52 && header[1] === 0x49 && header[2] === 0x46 && header[3] === 0x46 &&
      header[8] === 0x57 && header[9] === 0x41 && header[10] === 0x56 && header[11] === 0x45) {
    return '.wav'
  }
  if (header[0] === 0x1a && header[1] === 0x45 && header[2] === 0xdf && header[3] === 0xa3) {
    return '.webm'
  }
  if (header.length >= 8 && header[4] === 0x66 && header[5] === 0x74 && header[6] === 0x79 && header[7] === 0x70) {
    return '.m4a'
  }
  if (
    (header[0] === 0x49 && header[1] === 0x44 && header[2] === 0x33) ||
    (header.length >= 2 && header[0] === 0xff && (header[1] & 0xe0) === 0xe0)
  ) {
    return '.mp3'
  }
  return null
}

export async function validateAudioFile(file) {
  if (!file || file.size === 0) throw new Error('The selected audio file is empty.')
  if (file.size > MAX_AUDIO_UPLOAD_BYTES) {
    throw new Error(`Audio files must be no larger than ${formatFileSize(MAX_AUDIO_UPLOAD_BYTES)}.`)
  }

  const extension = `.${file.name.split('.').pop()?.toLowerCase() || ''}`
  if (!Object.hasOwn(extensionTypes, extension)) {
    throw new Error('Choose a WAV, MP3, M4A, or WebM audio file.')
  }

  const header = new Uint8Array(await file.slice(0, 16).arrayBuffer())
  if (detectedAudioType(header) !== extension) {
    throw new Error('The file content does not match a supported audio format.')
  }
  return extensionTypes[extension]
}

export function formatFileSize(bytes) {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

const audioService = {
  async list({ consultationId, skip = 0, limit = 100 } = {}) {
    const response = await api.get('/recordings', {
      params: { consultation_id: consultationId, skip, limit },
    })
    return response.data
  },

  async upload(consultationId, file, durationSeconds, onProgress) {
    const formData = new FormData()
    formData.append('consultation_id', String(consultationId))
    formData.append('file', file, file.name)
    if (Number.isFinite(durationSeconds) && durationSeconds >= 0) {
      formData.append('duration_seconds', String(durationSeconds))
    }
    const response = await api.post('/recordings/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (event) => {
        if (event.total) onProgress?.(Math.round((event.loaded * 100) / event.total))
      },
    })
    return response.data
  },

  async getAudio(recordingId, signal) {
    const response = await api.get(`/recordings/${recordingId}/audio`, {
      responseType: 'blob',
      signal,
    })
    return response.data
  },

  async archive(recordingId) {
    const response = await api.delete(`/recordings/${recordingId}`)
    return response.data
  },
}

export default audioService
