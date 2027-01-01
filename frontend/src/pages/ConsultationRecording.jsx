import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { AlertCircle, ArrowLeft, Loader2, Mic, ShieldCheck, Trash2 } from 'lucide-react'
import AudioPlayer from '../components/audio/AudioPlayer'
import AudioRecorder from '../components/audio/AudioRecorder'
import AudioUploader from '../components/audio/AudioUploader'
import MedicalExtractionPanel from '../components/consultations/MedicalExtractionPanel'
import SoapNotePanel from '../components/consultations/SoapNotePanel'
import PrescriptionDraftPanel from '../components/consultations/PrescriptionDraftPanel'
import TranscriptionPanel from '../components/audio/TranscriptionPanel'
import Button from '../components/common/Button'
import DashboardLayout from '../components/layout/DashboardLayout'
import audioService from '../services/audioService'
import consultationService from '../services/consultationService'
import patientService from '../services/patientService'

function formatDateTime(value) {
  return new Date(value).toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function ConsultationRecording() {
  const { consultationId } = useParams()
  return <ConsultationRecordingPage key={consultationId} consultationId={consultationId} />
}

function ConsultationRecordingPage({ consultationId }) {
  const navigate = useNavigate()
  const [consultation, setConsultation] = useState(null)
  const [patient, setPatient] = useState(null)
  const [recordings, setRecordings] = useState([])
  const [transcriptRefreshKey, setTranscriptRefreshKey] = useState(0)
  const [hasConsent, setHasConsent] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  const loadRecordings = useCallback(async () => {
    const items = await audioService.list({ consultationId: Number(consultationId) })
    setRecordings(items)
  }, [consultationId])

  useEffect(() => {
    let isCurrent = true
    Promise.all([
      consultationService.getById(consultationId),
      audioService.list({ consultationId: Number(consultationId) }),
    ])
      .then(async ([consultationData, recordingsData]) => {
        const patientData = await patientService.getById(consultationData.patient_id)
        if (!isCurrent) return
        setConsultation(consultationData)
        setPatient(patientData)
        setRecordings(recordingsData)
      })
      .catch((loadError) => {
        if (isCurrent) setError(loadError.message || 'Unable to load consultation recordings.')
      })
      .finally(() => {
        if (isCurrent) setIsLoading(false)
      })
    return () => {
      isCurrent = false
    }
  }, [consultationId])

  const upload = async (file, durationSeconds, onProgress) => {
    const result = await audioService.upload(
      Number(consultationId),
      file,
      durationSeconds,
      onProgress,
    )
    try {
      await loadRecordings()
    } catch {
      setError('Upload succeeded, but the saved recordings list could not be refreshed.')
    }
    setTranscriptRefreshKey((current) => current + 1)
    return result
  }

  const notifyTranscriptChanged = useCallback(() => {
    setTranscriptRefreshKey((current) => current + 1)
  }, [])

  const archiveRecording = async (recording) => {
    if (
      !window.confirm(
        `Remove recording "${recording.file_name}"? Server settings determine whether it is archived or permanently deleted.`,
      )
    ) {
      return
    }
    setError('')
    try {
      await audioService.archive(recording.id)
      await loadRecordings()
    } catch (archiveError) {
      setError(archiveError.message || 'Unable to archive the recording.')
    }
  }

  return (
    <DashboardLayout title="Consultation Recordings">
      <div className="mx-auto max-w-4xl space-y-6">
        <Button variant="outline" size="sm" onClick={() => navigate('/consultations')}>
          <ArrowLeft className="h-4 w-4" />
          Back to consultations
        </Button>

        {error && (
          <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800" role="alert">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {error}
          </div>
        )}

        {isLoading ? (
          <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white py-14 text-sm text-slate-500">
            <Loader2 className="mr-2 h-5 w-5 animate-spin text-teal-600" />
            Loading consultation...
          </div>
        ) : consultation ? (
          <>
            <header className="rounded-xl border border-slate-200 bg-white p-5">
              <div className="flex items-start gap-3">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-teal-50 text-teal-700">
                  <Mic className="h-5 w-5" />
                </span>
                <div>
                  <h2 className="text-xl font-bold text-slate-900">
                    Consultation #{consultation.id}
                  </h2>
                  <p className="mt-1 text-sm text-slate-600">
                    {patient?.full_name || `Patient #${consultation.patient_id}`}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {formatDateTime(consultation.consultation_date)} · {consultation.chief_complaint}
                  </p>
                </div>
              </div>
            </header>

            <section className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
              <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
              <div>
                <h3 className="font-semibold">Recording consent and privacy</h3>
                <p className="mt-1 text-xs leading-relaxed">
                  Before recording, inform the patient and obtain consent as required by your
                  institution and applicable law. Audio is stored privately and accessible only
                  through authorized consultation access. This notice and confirmation do not
                  establish legal or institutional compliance.
                </p>
                <label className="mt-3 flex items-start gap-2.5 text-xs font-medium">
                  <input
                    type="checkbox"
                    checked={hasConsent}
                    onChange={(event) => setHasConsent(event.target.checked)}
                    className="mt-0.5 h-4 w-4 accent-teal-600"
                  />
                  I confirm the patient has been informed and has consented to this recording
                  according to applicable requirements.
                </label>
              </div>
            </section>

            <div className="grid gap-5 md:grid-cols-2">
              <AudioRecorder
                consultationId={consultation.id}
                hasConsent={hasConsent}
                onUpload={upload}
              />
              <AudioUploader onUpload={upload} />
            </div>

            <section className="space-y-3">
              <div>
                <h3 className="text-lg font-semibold text-slate-900">Saved recordings</h3>
                <p className="text-xs text-slate-500">
                  Recordings are fetched through authenticated, consultation-scoped access.
                </p>
              </div>
              {recordings.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-300 bg-white px-5 py-8 text-center text-sm text-slate-500">
                  No recordings have been saved for this consultation.
                </div>
              ) : (
                <div className="space-y-3">
                  {recordings.map((recording) => (
                    <article
                      key={recording.id}
                      className="rounded-xl border border-slate-200 bg-white p-4"
                    >
                      <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <h4 className="text-sm font-semibold text-slate-900">
                            {recording.file_name}
                          </h4>
                          <p className="mt-1 text-xs text-slate-500">
                            {formatDateTime(recording.created_at)} ·{' '}
                            {(recording.file_size / (1024 * 1024)).toFixed(1)} MB
                            {recording.duration_seconds != null &&
                              ` · ${Math.floor(recording.duration_seconds / 60)}:${String(
                                Math.floor(recording.duration_seconds % 60),
                              ).padStart(2, '0')}`}
                          </p>
                        </div>
                        <Button
                          variant="ghost"
                          size="sm"
                          aria-label={`Remove ${recording.file_name}`}
                          onClick={() => archiveRecording(recording)}
                        >
                          <Trash2 className="h-4 w-4" />
                          Remove
                        </Button>
                      </div>
                      <AudioPlayer recording={recording} />
                      <TranscriptionPanel
                        recording={recording}
                        onTranscriptChanged={notifyTranscriptChanged}
                      />
                    </article>
                  ))}
                </div>
              )}
            </section>
            <MedicalExtractionPanel
              consultationId={consultation.id}
              refreshKey={transcriptRefreshKey}
              onExtractionChanged={notifyTranscriptChanged}
            />
            <SoapNotePanel
              consultationId={consultation.id}
              refreshKey={transcriptRefreshKey}
            />
            <PrescriptionDraftPanel
              consultationId={consultation.id}
              refreshKey={transcriptRefreshKey}
            />
          </>
        ) : null}
      </div>
    </DashboardLayout>
  )
}

export default ConsultationRecording
