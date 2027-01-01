import { useEffect, useState } from 'react'
import { AlertCircle, Loader2, Music2 } from 'lucide-react'
import audioService from '../../services/audioService'

function AudioPlayer({ recording }) {
  const [audioUrl, setAudioUrl] = useState('')
  const [error, setError] = useState('')
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    const controller = new AbortController()
    let objectUrl = ''

    audioService
      .getAudio(recording.id, controller.signal)
      .then((blob) => {
        if (controller.signal.aborted) return
        objectUrl = URL.createObjectURL(blob)
        setAudioUrl(objectUrl)
      })
      .catch((requestError) => {
        if (!controller.signal.aborted) {
          setError(requestError.message || 'Unable to load this recording.')
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setIsLoading(false)
      })

    return () => {
      controller.abort()
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [recording.id])

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 text-xs text-slate-500">
        <Loader2 className="h-4 w-4 animate-spin" />
        Loading secure audio...
      </div>
    )
  }

  if (error) {
    return (
      <p className="flex items-center gap-2 text-xs text-rose-700" role="alert">
        <AlertCircle className="h-4 w-4" />
        {error}
      </p>
    )
  }

  return (
    <div className="flex items-center gap-3">
      <Music2 className="h-4 w-4 shrink-0 text-teal-600" />
      <audio
        controls
        preload="metadata"
        src={audioUrl}
        className="h-10 w-full"
        onError={() => setError('The browser could not play this audio file.')}
        aria-label={`Play ${recording.file_name}`}
      >
        Your browser does not support audio playback.
      </audio>
    </div>
  )
}

export default AudioPlayer
