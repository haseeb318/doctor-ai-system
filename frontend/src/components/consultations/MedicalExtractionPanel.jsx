import { useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, Loader2, Pencil, RotateCcw, WandSparkles } from 'lucide-react'
import Button from '../common/Button'
import medicalExtractionService from '../../services/medicalExtractionService'
import transcriptService from '../../services/transcriptService'

const EXTRACTION_SECTIONS = [
  ['Chief Complaint', 'chief_complaint'],
  ['Symptoms', 'symptoms'],
  ['Medical History', 'medical_history'],
  ['Current Medications', 'current_medications'],
  ['Allergies', 'allergies'],
  ['Family History', 'family_history'],
  ['Social History', 'social_history'],
  ['Examination Findings', 'examination_findings'],
  ['Vital Signs', 'vital_signs'],
  ['Doctor Observations', 'doctor_observations'],
  ['Follow-up Instructions', 'follow_up_instructions'],
  ['Uncertain Information', 'uncertain_information'],
  ['Missing Information', 'missing_information'],
]

function formatLabel(value) {
  return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function renderValue(value) {
  if (value == null || value === '') {
    return <span className="text-slate-400">Not stated</span>
  }
  if (Array.isArray(value)) {
    if (value.length === 0) {
      return <span className="text-slate-400">Not mentioned</span>
    }
    return (
      <ul className="space-y-2">
        {value.map((item, index) => (
          <li key={`${index}-${typeof item === 'string' ? item : 'item'}`} className="rounded-lg bg-white p-3">
            {renderValue(item)}
          </li>
        ))}
      </ul>
    )
  }
  if (typeof value === 'object') {
    const visibleEntries = Object.entries(value).filter(
      ([, entry]) => entry != null && entry !== '',
    )
    if (visibleEntries.length === 0) {
      return <span className="text-slate-400">Not stated</span>
    }
    return (
      <dl className="space-y-1">
        {visibleEntries.map(([key, entry]) => (
          <div key={key} className="grid gap-1 sm:grid-cols-[8rem_1fr]">
            <dt className="text-xs font-medium text-slate-500">{formatLabel(key)}</dt>
            <dd className="text-sm text-slate-800">{renderValue(entry)}</dd>
          </div>
        ))}
      </dl>
    )
  }
  return <span className="whitespace-pre-wrap">{String(value)}</span>
}

function MedicalExtractionPanel({ consultationId, refreshKey, onExtractionChanged }) {
  const [transcript, setTranscript] = useState(null)
  const [extraction, setExtraction] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [hasProcessingApproval, setHasProcessingApproval] = useState(false)
  const [isEditing, setIsEditing] = useState(false)
  const [draft, setDraft] = useState('')

  useEffect(() => {
    let isCurrent = true
    Promise.all([
        transcriptService.listByConsultation(consultationId),
        medicalExtractionService.getByConsultation(consultationId).catch((loadError) => {
          if (loadError.status === 404) return null
          throw loadError
        }),
    ])
      .then(([transcripts, latestExtraction]) => {
        if (!isCurrent) return
        const latestTranscript =
          transcripts.find((item) => item.transcription_status === 'completed') || null
        setTranscript(latestTranscript)
        setExtraction(latestExtraction)
        setError('')
      })
      .catch((loadError) => {
        if (isCurrent) {
          setError(loadError.message || 'Unable to load transcript or extraction.')
        }
      })
      .finally(() => {
        if (isCurrent) setIsLoading(false)
      })
    return () => {
      isCurrent = false
    }
  }, [consultationId, refreshKey])

  useEffect(() => {
    if (!['pending', 'processing'].includes(extraction?.extraction_status)) return undefined
    const timer = window.setInterval(() => {
      medicalExtractionService
        .getByConsultation(consultationId)
        .then(setExtraction)
        .catch((loadError) => {
          setError(loadError.message || 'Unable to refresh extraction status.')
        })
    }, 2500)
    return () => window.clearInterval(timer)
  }, [consultationId, extraction?.extraction_status])

  const startExtraction = async () => {
    if (!hasProcessingApproval) {
      setError('Confirm the required approvals before sending this transcript to Gemini.')
      return
    }
    setIsSubmitting(true)
    setError('')
    try {
      const result = await medicalExtractionService.extract(consultationId)
      setExtraction(result)
      onExtractionChanged?.()
    } catch (requestError) {
      setError(requestError.message || 'Unable to start medical information extraction.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const beginEditing = () => {
    const data = extraction.corrected_data ?? extraction.extracted_data
    setDraft(JSON.stringify(data, null, 2))
    setIsEditing(true)
    setError('')
  }

  const saveCorrections = async () => {
    let correctedData
    try {
      correctedData = JSON.parse(draft)
    } catch {
      setError('Enter valid JSON before saving corrections.')
      return
    }
    setIsSubmitting(true)
    setError('')
    try {
      const updated = await medicalExtractionService.update(extraction.id, correctedData)
      setExtraction(updated)
      setIsEditing(false)
      onExtractionChanged?.()
    } catch (saveError) {
      setError(saveError.message || 'Unable to save medical extraction corrections.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const currentTranscriptText = transcript
    ? (transcript.corrected_text ?? transcript.transcript_text)
    : ''
  const displayedData = extraction?.corrected_data ?? extraction?.extracted_data
  const showExtractButton =
    !extraction ||
    extraction.extraction_status === 'failed' ||
    (extraction.extraction_status === 'completed' && extraction.is_outdated)

  return (
    <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold text-slate-900">Medical Information Extraction</h3>
          <p className="mt-1 text-xs text-slate-500">
            Extracted details are unverified. Review them against the transcript before using
            them in clinical documentation.
          </p>
        </div>
        {extraction?.extraction_status === 'completed' && !extraction.is_outdated && (
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700">
            <CheckCircle2 className="h-4 w-4" />
            Current
          </span>
        )}
        {['pending', 'processing'].includes(extraction?.extraction_status) && (
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-700" role="status">
            <Loader2 className="h-4 w-4 animate-spin" />
            {extraction.extraction_status === 'pending' ? 'Pending' : 'Processing'}
          </span>
        )}
        {extraction?.extraction_status === 'failed' && (
          <span className="text-xs font-medium text-rose-700">Failed</span>
        )}
      </div>

      <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
        This request sends the saved transcript to Google Gemini. Verify institutional approval,
        required patient notices/consent, and data-processing arrangements before continuing.
        This confirmation does not establish regulatory compliance.
        <label className="mt-2 flex items-start gap-2 font-medium">
          <input
            type="checkbox"
            checked={hasProcessingApproval}
            onChange={(event) => setHasProcessingApproval(event.target.checked)}
            className="mt-0.5 h-4 w-4 accent-teal-600"
            disabled={['pending', 'processing'].includes(extraction?.extraction_status)}
          />
          I confirm the required approvals for processing this transcript are in place.
        </label>
      </div>

      {isLoading ? (
        <p className="flex items-center gap-2 text-sm text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading saved transcript...
        </p>
      ) : transcript ? (
        <details open className="rounded-lg border border-slate-200 bg-slate-50 p-3">
          <summary className="cursor-pointer text-sm font-semibold text-slate-800">
            Source transcript #{transcript.id}
          </summary>
          <p className="mt-3 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
            {currentTranscriptText}
          </p>
        </details>
      ) : (
        <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-600">
          Save a completed transcript for this consultation before extracting medical information.
        </p>
      )}

      {extraction?.is_outdated && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900" role="alert">
          This extraction came from an older transcript version. Regenerate it before relying on
          these results.
          <details className="mt-2">
            <summary className="cursor-pointer text-xs font-semibold">Transcript version used</summary>
            <p className="mt-2 whitespace-pre-wrap text-xs">{extraction.source_transcript_text}</p>
          </details>
        </div>
      )}

      {showExtractButton && transcript && (
        <Button
          size="sm"
          onClick={startExtraction}
          disabled={!hasProcessingApproval || isSubmitting || !currentTranscriptText.trim()}
        >
          {isSubmitting ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : extraction?.extraction_status === 'failed' ? (
            <RotateCcw className="h-4 w-4" />
          ) : (
            <WandSparkles className="h-4 w-4" />
          )}
          {extraction?.extraction_status === 'failed'
            ? 'Retry Extraction'
            : extraction?.is_outdated
              ? 'Regenerate Extraction'
              : 'Extract Medical Information'}
        </Button>
      )}

      {extraction?.extraction_status === 'failed' && (
        <p className="text-sm text-rose-700">{extraction.error_message || 'Extraction failed.'}</p>
      )}

      {extraction?.extraction_status === 'completed' && displayedData && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs text-slate-500">
              {extraction.corrected_data
                ? 'Showing doctor-corrected information. The original AI extraction is preserved.'
                : `AI-extracted information · ${extraction.model_name || 'configured Gemini model'}`}
            </p>
            {!isEditing && !extraction.is_outdated && (
              <Button size="sm" variant="outline" onClick={beginEditing}>
                <Pencil className="h-3.5 w-3.5" />
                Correct Extraction
              </Button>
            )}
          </div>

          {isEditing ? (
            <div className="space-y-2">
              <label
                htmlFor={`medical-extraction-${extraction.id}`}
                className="block text-sm font-medium text-slate-700"
              >
                Corrected structured information (JSON)
              </label>
              <textarea
                id={`medical-extraction-${extraction.id}`}
                rows={18}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs focus:border-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-100"
              />
              <div className="flex gap-2">
                <Button size="sm" onClick={saveCorrections} disabled={isSubmitting}>
                  {isSubmitting ? 'Saving...' : 'Save Corrections'}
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
            <div className="grid gap-3 md:grid-cols-2">
              {EXTRACTION_SECTIONS.map(([title, field]) => (
                <section key={field} className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-600">
                    {title}
                  </h4>
                  <div className="text-sm text-slate-800">{renderValue(displayedData[field])}</div>
                </section>
              ))}
            </div>
          )}
        </div>
      )}

      {error && (
        <p className="flex items-center gap-2 text-sm text-rose-700" role="alert">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </p>
      )}
    </section>
  )
}

export default MedicalExtractionPanel
