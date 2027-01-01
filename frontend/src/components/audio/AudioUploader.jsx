import { useRef, useState } from 'react'
import { AlertCircle, CheckCircle2, FileAudio, Upload } from 'lucide-react'
import Button from '../common/Button'
import { formatFileSize, validateAudioFile } from '../../services/audioService'

function AudioUploader({ onUpload, disabled = false }) {
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [error, setError] = useState('')
  const [progress, setProgress] = useState(0)
  const [status, setStatus] = useState('idle')

  const selectFile = async (event) => {
    const selected = event.target.files?.[0]
    event.target.value = ''
    setError('')
    setProgress(0)
    setStatus('idle')
    if (!selected) return
    try {
      await validateAudioFile(selected)
      setFile(selected)
    } catch (validationError) {
      setFile(null)
      setError(validationError.message)
    }
  }

  const upload = async () => {
    if (!file) return
    setError('')
    setStatus('uploading')
    try {
      await onUpload(file, undefined, setProgress)
      setStatus('success')
    } catch (uploadError) {
      setStatus('error')
      setError(uploadError.message || 'The audio upload failed.')
    }
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="mb-4 flex items-center gap-3">
        <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
          <Upload className="h-5 w-5" />
        </span>
        <div>
          <h3 className="font-semibold text-slate-900">Upload an existing recording</h3>
          <p className="text-xs text-slate-500">WAV, MP3, M4A, or WebM</p>
        </div>
      </div>

      <input
        ref={inputRef}
        type="file"
        accept=".wav,.mp3,.m4a,.webm,audio/wav,audio/mpeg,audio/mp4,audio/webm"
        className="sr-only"
        onChange={selectFile}
        disabled={disabled || status === 'uploading'}
        aria-label="Choose an audio recording"
      />
      <div className="flex flex-wrap items-center gap-2">
        <Button
          variant="outline"
          onClick={() => inputRef.current?.click()}
          disabled={disabled || status === 'uploading'}
        >
          <FileAudio className="h-4 w-4" />
          Choose audio
        </Button>
        {file && (
          <span className="text-xs text-slate-600">
            {file.name} · {formatFileSize(file.size)}
          </span>
        )}
        {file && (
          <Button
            onClick={upload}
            disabled={disabled || status === 'uploading' || status === 'success'}
          >
            {status === 'uploading'
              ? `Uploading ${progress}%`
              : status === 'success'
                ? 'Uploaded'
                : 'Upload file'}
          </Button>
        )}
      </div>

      {status === 'uploading' && (
        <progress className="mt-3 h-2 w-full accent-teal-600" value={progress} max="100">
          {progress}%
        </progress>
      )}
      {status === 'success' && (
        <p className="mt-3 flex items-center gap-2 text-xs text-emerald-700" role="status">
          <CheckCircle2 className="h-4 w-4" />
          Upload confirmed by the server.
        </p>
      )}
      {error && (
        <p className="mt-3 flex items-center gap-2 text-xs text-rose-700" role="alert">
          <AlertCircle className="h-4 w-4" />
          {error}
        </p>
      )}
    </section>
  )
}

export default AudioUploader
