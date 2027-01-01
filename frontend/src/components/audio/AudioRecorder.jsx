import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  Mic,
  Pause,
  Play,
  RotateCcw,
  Square,
  Upload,
} from 'lucide-react'
import Button from '../common/Button'
import RecordingStatus from './RecordingStatus'
import { validateAudioFile } from '../../services/audioService'

const recordingTypes = [
  { mimeType: 'audio/webm;codecs=opus', extension: 'webm' },
  { mimeType: 'audio/webm', extension: 'webm' },
  { mimeType: 'audio/mp4;codecs=mp4a.40.2', extension: 'm4a' },
  { mimeType: 'audio/mp4', extension: 'm4a' },
]

function formatDuration(seconds) {
  const total = Math.floor(seconds)
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`
}

function AudioRecorder({ consultationId, hasConsent, onUpload }) {
  const [status, setStatus] = useState('idle')
  const [duration, setDuration] = useState(0)
  const [audioUrl, setAudioUrl] = useState('')
  const [error, setError] = useState('')
  const [uploadState, setUploadState] = useState('idle')
  const [uploadProgress, setUploadProgress] = useState(0)
  const recorderRef = useRef(null)
  const streamRef = useRef(null)
  const chunksRef = useRef([])
  const interruptedRef = useRef(false)
  const timerRef = useRef(null)
  const startedAtRef = useRef(0)
  const elapsedRef = useRef(0)

  useEffect(
    () => () => {
      window.clearInterval(timerRef.current)
      if (recorderRef.current && recorderRef.current.state !== 'inactive') {
        recorderRef.current.onstop = null
        recorderRef.current.stop()
      }
      streamRef.current?.getTracks().forEach((track) => track.stop())
      if (audioUrl) URL.revokeObjectURL(audioUrl)
    },
    [audioUrl],
  )

  const stopTracks = () => {
    window.clearInterval(timerRef.current)
    timerRef.current = null
    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null
  }

  const startTimer = () => {
    startedAtRef.current = Date.now()
    timerRef.current = window.setInterval(() => {
      setDuration(elapsedRef.current + (Date.now() - startedAtRef.current) / 1000)
    }, 250)
  }

  const startRecording = async () => {
    setError('')
    setUploadState('idle')
    if (!hasConsent) {
      setError('Confirm patient consent before starting a recording.')
      return
    }
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError('Audio recording is not supported by this browser.')
      setStatus('error')
      return
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      const preferred = recordingTypes.find(({ mimeType }) =>
        typeof MediaRecorder.isTypeSupported === 'function' &&
        MediaRecorder.isTypeSupported(mimeType),
      )
      const recorder = preferred
        ? new MediaRecorder(stream, { mimeType: preferred.mimeType })
        : new MediaRecorder(stream)
      chunksRef.current = []
      interruptedRef.current = false
      elapsedRef.current = 0
      setDuration(0)
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data)
      }
      recorder.onerror = () => {
        interruptedRef.current = true
        setError('Recording was interrupted. Please try again.')
        setStatus('error')
        stopTracks()
        if (recorder.state !== 'inactive') recorder.stop()
      }
      recorder.onstop = () => {
        stopTracks()
        if (interruptedRef.current) {
          setStatus('error')
          return
        }
        const mimeType = recorder.mimeType || chunksRef.current[0]?.type || ''
        const blob = new Blob(chunksRef.current, { type: mimeType })
        if (!blob.size) {
          setError('No audio was captured. Check the microphone and try again.')
          setStatus('error')
          return
        }
        const extension = recordingTypes.find(({ mimeType: candidate }) =>
          mimeType.toLowerCase().startsWith(candidate.split(';')[0]),
        )?.extension
        if (!extension) {
          setError('This browser produced an unsupported recording format.')
          setStatus('error')
          return
        }
        setAudioUrl(URL.createObjectURL(blob))
        setStatus('ready')
      }
      stream.getAudioTracks().forEach((track) => {
        track.addEventListener(
          'ended',
          () => {
            if (recorder.state !== 'inactive') {
              interruptedRef.current = true
              setError('Microphone access ended before recording finished.')
              setStatus('error')
              recorder.stop()
            }
          },
          { once: true },
        )
      })
      recorderRef.current = recorder
      recorder.start()
      startTimer()
      setStatus('recording')
    } catch (recordingError) {
      stopTracks()
      if (recordingError.name === 'NotAllowedError' || recordingError.name === 'SecurityError') {
        setError('Microphone permission was denied. Allow microphone access and try again.')
      } else if (recordingError.name === 'NotFoundError' || recordingError.name === 'DevicesNotFoundError') {
        setError('No microphone is available on this device.')
      } else {
        setError(recordingError.message || 'Unable to access the microphone.')
      }
      setStatus('error')
    }
  }

  const pauseRecording = () => {
    const recorder = recorderRef.current
    if (recorder?.state !== 'recording') return
    elapsedRef.current += (Date.now() - startedAtRef.current) / 1000
    setDuration(elapsedRef.current)
    window.clearInterval(timerRef.current)
    recorder.pause()
    setStatus('paused')
  }

  const resumeRecording = () => {
    const recorder = recorderRef.current
    if (recorder?.state !== 'paused') return
    recorder.resume()
    startTimer()
    setStatus('recording')
  }

  const stopRecording = () => {
    const recorder = recorderRef.current
    if (!recorder || recorder.state === 'inactive') return
    if (recorder.state === 'recording') {
      elapsedRef.current += (Date.now() - startedAtRef.current) / 1000
      setDuration(elapsedRef.current)
    }
    window.clearInterval(timerRef.current)
    recorder.stop()
  }

  const discardRecording = () => {
    const confirmation =
      uploadState === 'success'
        ? 'Clear this local preview? The saved consultation recording will remain available.'
        : 'Discard this local recording? It has not been saved to a consultation.'
    if (!window.confirm(confirmation)) {
      return
    }
    if (audioUrl) URL.revokeObjectURL(audioUrl)
    setAudioUrl('')
    setDuration(0)
    setError('')
    setUploadState('idle')
    setStatus('idle')
    chunksRef.current = []
  }

  const uploadRecording = async () => {
    if (!audioUrl) return
    setError('')
    setUploadState('uploading')
    try {
      const mimeType = recorderRef.current?.mimeType || chunksRef.current[0]?.type || ''
      const extension = recordingTypes.find(({ mimeType: candidate }) =>
        mimeType.toLowerCase().startsWith(candidate.split(';')[0]),
      )?.extension
      const blob = await fetch(audioUrl).then((response) => response.blob())
      const file = new File([blob], `consultation-${consultationId}-${Date.now()}.${extension}`, {
        type: mimeType,
      })
      await validateAudioFile(file)
      await onUpload(file, duration, setUploadProgress)
      setUploadState('success')
    } catch (uploadError) {
      setUploadState('error')
      setError(uploadError.message || 'The recording upload failed.')
    }
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="mb-4 flex items-center gap-3">
        <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-rose-50 text-rose-700">
          <Mic className="h-5 w-5" />
        </span>
        <div>
          <h3 className="font-semibold text-slate-900">Record consultation audio</h3>
          <p className="text-xs text-slate-500">Your browser will request microphone access.</p>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-50 p-4">
        <RecordingStatus status={status} />
        <span className="font-mono text-2xl tabular-nums text-slate-900" aria-label="Recording duration">
          {formatDuration(duration)}
        </span>
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        {status === 'idle' || status === 'error' ? (
          <Button onClick={startRecording} disabled={!hasConsent}>
            <Mic className="h-4 w-4" />
            Start recording
          </Button>
        ) : status === 'recording' ? (
          <>
            <Button variant="outline" onClick={pauseRecording}>
              <Pause className="h-4 w-4" />
              Pause
            </Button>
            <Button variant="danger" onClick={stopRecording}>
              <Square className="h-4 w-4" />
              Stop
            </Button>
          </>
        ) : status === 'paused' ? (
          <>
            <Button onClick={resumeRecording}>
              <Play className="h-4 w-4" />
              Resume
            </Button>
            <Button variant="danger" onClick={stopRecording}>
              <Square className="h-4 w-4" />
              Stop
            </Button>
          </>
        ) : null}

        {audioUrl && (
          <>
            <Button
              variant="outline"
              onClick={uploadRecording}
              disabled={uploadState === 'uploading' || uploadState === 'success'}
            >
              <Upload className="h-4 w-4" />
              {uploadState === 'uploading'
                ? `Uploading ${uploadProgress}%`
                : uploadState === 'success'
                  ? 'Saved'
                  : 'Save to consultation'}
            </Button>
            <Button variant="ghost" onClick={discardRecording}>
              <RotateCcw className="h-4 w-4" />
              Discard
            </Button>
          </>
        )}
      </div>

      {uploadState === 'uploading' && (
        <progress className="mt-3 h-2 w-full accent-teal-600" value={uploadProgress} max="100">
          {uploadProgress}%
        </progress>
      )}
      {uploadState === 'success' && (
        <p className="mt-3 text-xs text-emerald-700" role="status">
          Upload confirmed by the server.
        </p>
      )}
      {error && (
        <p className="mt-3 flex items-center gap-2 text-xs text-rose-700" role="alert">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </p>
      )}
      {audioUrl && (
        <div className="mt-4 border-t border-slate-100 pt-4">
          <p className="mb-2 text-xs font-medium text-slate-600">Recording preview</p>
          <audio controls src={audioUrl} className="h-10 w-full">
            Your browser does not support audio playback.
          </audio>
        </div>
      )}
    </section>
  )
}

export default AudioRecorder
