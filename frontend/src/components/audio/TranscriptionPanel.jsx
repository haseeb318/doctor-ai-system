import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertCircle, CheckCircle2, Loader2, Pencil, RotateCcw, WandSparkles } from 'lucide-react'
import Button from '../common/Button'
import transcriptService from '../../services/transcriptService'

function TranscriptionPanel({ recording, onTranscriptChanged }) {
  const [transcript, setTranscript] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [hasGeminiApproval, setHasGeminiApproval] = useState(false)
  const [isEditing, setIsEditing] = useState(false)
  const [draft, setDraft] = useState('')
  const previousStatus = useRef(null)

  useEffect(() => {
    if (
      transcript?.transcription_status === 'completed' &&
      previousStatus.current !== 'completed'
    ) {
      onTranscriptChanged()
    }
    previousStatus.current = transcript?.transcription_status ?? null
  }, [onTranscriptChanged, transcript?.transcription_status])

  const refreshTranscript = useCallback(async () => {
    const result = await transcriptService.getByRecording(recording.id)
    setTranscript(result)
    return result
  }, [recording.id])

  useEffect(() => {
    let isCurrent = true
    transcriptService
      .getByRecording(recording.id)
      .then((result) => {
        if (isCurrent) setTranscript(result)
      })
      .catch((loadError) => {
        if (isCurrent && loadError.status !== 404) {
          setError(loadError.message || 'Unable to load transcription status.')
        }
      })
      .finally(() => {
        if (isCurrent) setIsLoading(false)
      })
    return () => {
      isCurrent = false
    }
  }, [recording.id])

  useEffect(() => {
    if (!['pending', 'processing'].includes(transcript?.transcription_status)) return undefined
    const timer = window.setInterval(() => {
      refreshTranscript().catch((refreshError) => {
        setError(refreshError.message || 'Unable to refresh transcription status.')
      })
    }, 2500)
    return () => window.clearInterval(timer)
  }, [refreshTranscript, transcript?.transcription_status])

  const submitJob = async (retry = false) => {
    if (!hasGeminiApproval) {
      setError('Confirm the required approvals for sending this recording to Gemini.')
      return
    }
    setIsSubmitting(true)
    setError('')
    try {
      const result = retry
        ? await transcriptService.retry(recording.id)
        : await transcriptService.transcribe(recording.id)
      setTranscript(result)
    } catch (requestError) {
      setError(requestError.message || 'Unable to start Gemini transcription.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const saveCorrection = async () => {
    setIsSubmitting(true)
    setError('')
    try {
      const updated = await transcriptService.update(transcript.id, draft.trim())
      setTranscript(updated)
      setIsEditing(false)
      onTranscriptChanged()
    } catch (saveError) {
      setError(saveError.message || 'Unable to save the transcript correction.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const beginEditing = () => {
    setDraft(transcript.corrected_text ?? transcript.transcript_text)
    setIsEditing(true)
    setError('')
  }

  return (
    <section className="mt-4 border-t border-slate-100 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h5 className="text-sm font-semibold text-slate-900">Speech-to-text</h5>
        {transcript?.transcription_status === 'completed' && (
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700">
            <CheckCircle2 className="h-4 w-4" />
            Completed
          </span>
        )}
        {['pending', 'processing'].includes(transcript?.transcription_status) && (
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-700" role="status">
            <Loader2 className="h-4 w-4 animate-spin" />
            {transcript.transcription_status === 'pending'
              ? 'Transcription Pending'
              : 'Processing Audio'}
          </span>
        )}
        {transcript?.transcription_status === 'failed' && (
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-rose-700">
            <AlertCircle className="h-4 w-4" />
            Failed
          </span>
        )}
      </div>

      <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
        Transcription sends this recording to Google Gemini. Confirm your institution permits
        this processing and that required patient notices, consent, and data-processing
        arrangements are in place. Using Gemini does not itself establish regulatory compliance.
        <label className="mt-2 flex items-start gap-2 font-medium">
          <input
            type="checkbox"
            checked={hasGeminiApproval}
            onChange={(event) => setHasGeminiApproval(event.target.checked)}
            className="mt-0.5 h-4 w-4 accent-teal-600"
            disabled={['pending', 'processing'].includes(transcript?.transcription_status)}
          />
          I confirm the required approvals for sending this recording to Gemini are in place.
        </label>
      </div>

      {isLoading ? (
        <p className="mt-3 flex items-center gap-2 text-xs text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" />
          Checking transcription status...
        </p>
      ) : !transcript ? (
        <div className="mt-3">
          <Button
            size="sm"
            onClick={() => submitJob()}
            disabled={!hasGeminiApproval || isSubmitting}
          >
            {isSubmitting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <WandSparkles className="h-4 w-4" />
            )}
            Transcribe Audio
          </Button>
        </div>
      ) : transcript.transcription_status === 'failed' ? (
        <div className="mt-3 space-y-2">
          <p className="text-xs text-rose-700">{transcript.error_message || 'Transcription failed.'}</p>
          <Button
            size="sm"
            onClick={() => submitJob(true)}
            disabled={!hasGeminiApproval || isSubmitting}
          >
            {isSubmitting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <RotateCcw className="h-4 w-4" />
            )}
            Retry
          </Button>
        </div>
      ) : transcript.transcription_status === 'completed' ? (
        <div className="mt-3 space-y-3">
          <div>
            <p className="mb-1 text-xs font-medium text-slate-500">Original Gemini transcript</p>
            <p className="rounded-lg bg-slate-50 p-3 text-sm leading-relaxed text-slate-800 whitespace-pre-wrap">
              {transcript.transcript_text}
            </p>
          </div>
          {transcript.corrected_text && (
            <div>
              <p className="mb-1 text-xs font-medium text-slate-500">Doctor-corrected version</p>
              <p className="rounded-lg bg-teal-50 p-3 text-sm leading-relaxed text-slate-800 whitespace-pre-wrap">
                {transcript.corrected_text}
              </p>
            </div>
          )}
          {isEditing ? (
            <div className="space-y-2">
              <label
                htmlFor={`transcript-correction-${transcript.id}`}
                className="block text-xs font-medium text-slate-700"
              >
                Corrected transcript
              </label>
              <textarea
                id={`transcript-correction-${transcript.id}`}
                rows={5}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-100"
              />
              <div className="flex gap-2">
                <Button size="sm" onClick={saveCorrection} disabled={isSubmitting || !draft.trim()}>
                  {isSubmitting ? 'Saving...' : 'Save Changes'}
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setIsEditing(false)}
                  disabled={isSubmitting}
                >
                  Cancel
                </Button>
              </div>
            </div>
          ) : (
            <Button size="sm" variant="outline" onClick={beginEditing}>
              <Pencil className="h-3.5 w-3.5" />
              Edit Transcript
            </Button>
          )}
        </div>
      ) : null}

      {error && (
        <p className="mt-3 flex items-center gap-2 text-xs text-rose-700" role="alert">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </p>
      )}
    </section>
  )
}

export default TranscriptionPanel
