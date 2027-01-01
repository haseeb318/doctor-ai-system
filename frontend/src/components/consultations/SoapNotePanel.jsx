import { useCallback, useEffect, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileText,
  Loader2,
  Pencil,
  RotateCcw,
  Save,
  WandSparkles,
} from 'lucide-react'
import Button from '../common/Button'
import clinicalNoteService from '../../services/clinicalNoteService'

const SOAP_SECTIONS = [
  {
    key: 'subjective',
    title: 'Subjective',
    textFields: ['chief_complaint', 'history_of_present_illness'],
    listFields: [
      'symptoms',
      'medical_history',
      'current_medications',
      'allergies',
      'family_history',
      'social_history',
    ],
  },
  {
    key: 'objective',
    title: 'Objective',
    textFields: [],
    listFields: ['vital_signs', 'physical_examination', 'other_findings'],
  },
  {
    key: 'assessment',
    title: 'Assessment',
    textFields: ['clinical_impression'],
    listFields: ['documented_diagnoses', 'uncertainties'],
  },
  {
    key: 'plan',
    title: 'Plan',
    textFields: [],
    listFields: ['treatment_plan', 'investigations', 'follow_up', 'patient_counseling'],
  },
]

const SOURCES = ['Patient-reported', 'Doctor-reported', 'Transcript', 'Unclear']
const ACTIVE_STATUSES = ['pending', 'processing']

function formatLabel(value) {
  return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function SoapNotePanel({ consultationId, refreshKey }) {
  const [note, setNote] = useState(null)
  const [versions, setVersions] = useState([])
  const [draft, setDraft] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [hasProcessingApproval, setHasProcessingApproval] = useState(false)
  const [isEditing, setIsEditing] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const loadVersions = useCallback(async () => {
    const allNotes = await clinicalNoteService.list({ consultationId, limit: 100 })
    setVersions(allNotes.filter((item) => item.transcript_id != null))
  }, [consultationId])

  const loadCurrent = useCallback(async () => {
    const [latest, allNotes] = await Promise.all([
      clinicalNoteService.getSoapByConsultation(consultationId).catch((loadError) => {
        if (loadError.status === 404) return null
        throw loadError
      }),
      clinicalNoteService.list({ consultationId, limit: 100 }),
    ])
    setNote(latest)
    setVersions(allNotes.filter((item) => item.transcript_id != null))
    setError('')
  }, [consultationId])

  useEffect(() => {
    let isCurrent = true
    loadCurrent()
      .catch((loadError) => {
        if (isCurrent) setError(loadError.message || 'Unable to load the SOAP note.')
      })
      .finally(() => {
        if (isCurrent) setIsLoading(false)
      })
    return () => {
      isCurrent = false
    }
  }, [loadCurrent, refreshKey])

  useEffect(() => {
    if (!ACTIVE_STATUSES.includes(note?.generation_status)) return undefined
    const timer = window.setInterval(() => {
      clinicalNoteService
        .getById(note.id)
        .then(setNote)
        .catch((loadError) => {
          setError(loadError.message || 'Unable to refresh SOAP generation status.')
        })
    }, 2500)
    return () => window.clearInterval(timer)
  }, [note?.generation_status, note?.id])

  const queueGeneration = async (regenerate = false) => {
    if (!hasProcessingApproval) {
      setError('Confirm the required approvals before sending consultation data to Gemini.')
      return
    }
    setIsSubmitting(true)
    setError('')
    setNotice('')
    try {
      const result =
        regenerate && note
          ? await clinicalNoteService.regenerateSoap(note.id)
          : await clinicalNoteService.generateSoap(consultationId)
      setNote(result)
      setIsEditing(false)
      setDraft(null)
      setNotice('SOAP draft generation has been queued.')
      await loadVersions()
    } catch (requestError) {
      setError(requestError.message || 'Unable to start SOAP note generation.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const beginEditing = () => {
    const original = note.corrected_soap ?? note.generated_soap
    if (!original) return
    setDraft(JSON.parse(JSON.stringify(original)))
    setIsEditing(true)
    setError('')
    setNotice('')
  }

  const updateTextField = (section, field, value) => {
    setDraft((current) => ({
      ...current,
      [section]: { ...current[section], [field]: value },
    }))
  }

  const updateStatement = (section, field, index, property, value) => {
    setDraft((current) => {
      const statements = [...current[section][field]]
      statements[index] = { ...statements[index], [property]: value }
      return { ...current, [section]: { ...current[section], [field]: statements } }
    })
  }

  const addStatement = (section, field) => {
    setDraft((current) => ({
      ...current,
      [section]: {
        ...current[section],
        [field]: [
          ...current[section][field],
          { text: '', source: 'Unclear', context: null },
        ],
      },
    }))
  }

  const removeStatement = (section, field, index) => {
    setDraft((current) => ({
      ...current,
      [section]: {
        ...current[section],
        [field]: current[section][field].filter((_, itemIndex) => itemIndex !== index),
      },
    }))
  }

  const saveCorrections = async () => {
    setIsSubmitting(true)
    setError('')
    setNotice('')
    try {
      const updated = await clinicalNoteService.update(note.id, {
        soap_content: draft,
        review_status: 'draft',
      })
      setNote(updated)
      setIsEditing(false)
      setDraft(null)
      setNotice('Doctor corrections were saved. The original AI-generated SOAP note is preserved.')
      await loadVersions()
    } catch (saveError) {
      setError(saveError.message || 'Unable to save SOAP corrections.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const markUnderReview = async () => {
    setIsSubmitting(true)
    setError('')
    try {
      const updated = await clinicalNoteService.update(note.id, {
        review_status: 'under_review',
      })
      setNote(updated)
      setNotice('This saved SOAP version is ready for approval.')
      await loadVersions()
    } catch (reviewError) {
      setError(reviewError.message || 'Unable to mark the SOAP note under review.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const approveNote = async () => {
    setIsSubmitting(true)
    setError('')
    try {
      const updated = await clinicalNoteService.approve(note.id)
      setNote(updated)
      setNotice('SOAP note approved.')
      await loadVersions()
    } catch (approvalError) {
      setError(approvalError.message || 'Unable to approve the SOAP note.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const downloadPdf = async () => {
    setIsSubmitting(true)
    setError('')
    try {
      const blob = await clinicalNoteService.downloadPdf(note.id)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `clinical-note-${note.id}.pdf`
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    } catch (downloadError) {
      setError(downloadError.message || 'Unable to export the PDF.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const displayedSoap = note?.corrected_soap ?? note?.generated_soap
  const isOutdated = note?.is_outdated
  const canReview =
    note?.generation_status === 'completed' &&
    !isOutdated &&
    note?.status !== 'approved'

  return (
    <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold text-slate-900">SOAP Clinical Note</h3>
          <p className="mt-1 text-xs text-slate-500">
            Gemini creates a draft only. A doctor must verify it against the source transcript
            and approve it before clinical use.
          </p>
        </div>
        {note && (
          <span
            className={`rounded-full px-2.5 py-1 text-xs font-medium ${
              note.status === 'approved'
                ? 'bg-emerald-100 text-emerald-800'
                : isOutdated
                  ? 'bg-amber-100 text-amber-900'
                  : note.generation_status === 'failed'
                    ? 'bg-rose-100 text-rose-800'
                    : 'bg-slate-100 text-slate-700'
            }`}
            role="status"
          >
            {isOutdated
              ? 'Outdated'
              : note.status === 'approved'
                ? 'Approved'
                : note.generation_status === 'pending'
                  ? 'Pending'
                  : note.generation_status === 'processing'
                    ? 'Processing'
                    : note.generation_status === 'failed'
                      ? 'Failed'
                      : formatLabel(note.review_status)}
          </span>
        )}
      </div>

      <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
        Generating or regenerating sends the saved transcript and medical extraction to Google
        Gemini. Confirm applicable patient notice/consent, institutional approval, and
        data-processing requirements first. This confirmation does not establish regulatory
        compliance.
        <label className="mt-2 flex items-start gap-2 font-medium">
          <input
            type="checkbox"
            checked={hasProcessingApproval}
            onChange={(event) => setHasProcessingApproval(event.target.checked)}
            className="mt-0.5 h-4 w-4 accent-teal-600"
            disabled={ACTIVE_STATUSES.includes(note?.generation_status)}
          />
          I confirm the required approvals for processing this consultation are in place.
        </label>
      </div>

      {isLoading ? (
        <p className="flex items-center gap-2 text-sm text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading saved SOAP notes...
        </p>
      ) : (
        <>
          {note && versions.length > 1 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-medium text-slate-600">Versions:</span>
              {versions.map((version, index) => (
                <button
                  key={version.id}
                  type="button"
                  onClick={() => {
                    setNote(version)
                    setIsEditing(false)
                    setDraft(null)
                  }}
                  className={`rounded-md border px-2 py-1 text-xs ${
                    version.id === note.id
                      ? 'border-teal-600 bg-teal-50 text-teal-800'
                      : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  v{versions.length - index}
                  {version.status === 'approved' ? ' · Approved' : ''}
                </button>
              ))}
            </div>
          )}

          {!note && (
            <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-600">
              Generate a SOAP draft after saving a completed transcript and current medical
              information extraction for this consultation.
            </p>
          )}

          {isOutdated && (
            <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900" role="alert">
              This note was generated from an older transcript or extraction version. It cannot
              be edited, approved, or exported as current. Generate a new version from the
              latest reviewed source data.
            </div>
          )}

          {ACTIVE_STATUSES.includes(note?.generation_status) && (
            <p className="flex items-center gap-2 text-sm text-blue-800" role="status">
              <Loader2 className="h-4 w-4 animate-spin" />
              {note.generation_status === 'pending' ? 'SOAP generation pending...' : 'Processing consultation...'}
            </p>
          )}

          {note?.generation_status === 'failed' && (
            <p className="text-sm text-rose-700" role="alert">
              {note.generation_error || 'SOAP note generation failed.'}
            </p>
          )}

          {note?.generation_status === 'completed' && displayedSoap && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                <span>
                  {note.corrected_soap
                    ? 'Showing doctor-corrected version; original AI output is preserved.'
                    : `AI-generated draft · ${note.model_name || 'configured Gemini model'}`}
                </span>
                <span>
                  Transcript #{note.transcript_id} · Extraction #{note.medical_extraction_id}
                </span>
              </div>

              {isEditing && draft ? (
                <div className="space-y-4">
                  {SOAP_SECTIONS.map((section) => (
                    <section key={section.key} className="space-y-3 rounded-lg border border-slate-200 p-4">
                      <h4 className="font-semibold text-slate-900">{section.title}</h4>
                      {section.textFields.map((field) => (
                        <label key={field} className="block space-y-1 text-sm font-medium text-slate-700">
                          {formatLabel(field)}
                          <textarea
                            rows={2}
                            value={draft[section.key][field] ?? ''}
                            onChange={(event) =>
                              updateTextField(section.key, field, event.target.value)
                            }
                            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm font-normal focus:border-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-100"
                          />
                        </label>
                      ))}
                      {section.listFields.map((field) => (
                        <div key={field} className="space-y-2">
                          <h5 className="text-sm font-medium text-slate-700">{formatLabel(field)}</h5>
                          {(draft[section.key][field] ?? []).map((item, index) => (
                            <div
                              key={`${section.key}-${field}-${index}`}
                              className="space-y-2 rounded-lg bg-slate-50 p-3"
                            >
                              <textarea
                                rows={2}
                                aria-label={`${formatLabel(field)} item ${index + 1}`}
                                value={item.text}
                                onChange={(event) =>
                                  updateStatement(section.key, field, index, 'text', event.target.value)
                                }
                                className="w-full rounded-md border border-slate-200 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none"
                              />
                              <div className="grid gap-2 sm:grid-cols-2">
                                <label className="text-xs text-slate-600">
                                  Source
                                  <select
                                    value={item.source}
                                    onChange={(event) =>
                                      updateStatement(section.key, field, index, 'source', event.target.value)
                                    }
                                    className="mt-1 w-full rounded-md border border-slate-200 bg-white px-2 py-1.5 text-sm"
                                  >
                                    {SOURCES.map((source) => (
                                      <option key={source} value={source}>{source}</option>
                                    ))}
                                  </select>
                                </label>
                                <label className="text-xs text-slate-600">
                                  Context (optional)
                                  <input
                                    value={item.context ?? ''}
                                    onChange={(event) =>
                                      updateStatement(
                                        section.key,
                                        field,
                                        index,
                                        'context',
                                        event.target.value || null,
                                      )
                                    }
                                    className="mt-1 w-full rounded-md border border-slate-200 px-2 py-1.5 text-sm"
                                  />
                                </label>
                              </div>
                              <button
                                type="button"
                                onClick={() => removeStatement(section.key, field, index)}
                                className="text-xs font-medium text-rose-700 hover:underline"
                              >
                                Remove item
                              </button>
                            </div>
                          ))}
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => addStatement(section.key, field)}
                          >
                            Add {formatLabel(field).toLowerCase()} item
                          </Button>
                        </div>
                      ))}
                    </section>
                  ))}

                  <label className="block space-y-1 text-sm font-medium text-slate-700">
                    Missing information
                    <textarea
                      rows={3}
                      value={(draft.missing_information ?? []).join('\n')}
                      onChange={(event) =>
                        setDraft((current) => ({
                          ...current,
                          missing_information: event.target.value
                            .split('\n')
                            .map((item) => item.trim())
                            .filter(Boolean),
                        }))
                      }
                      className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm font-normal focus:border-teal-500 focus:outline-none"
                    />
                  </label>
                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" onClick={saveCorrections} disabled={isSubmitting}>
                      <Save className="h-4 w-4" />
                      {isSubmitting ? 'Saving...' : 'Save corrections'}
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setIsEditing(false)
                        setDraft(null)
                      }}
                      disabled={isSubmitting}
                    >
                      Cancel
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="grid gap-3 md:grid-cols-2">
                  {SOAP_SECTIONS.map((section) => (
                    <section key={section.key} className="space-y-2 rounded-lg border border-slate-100 bg-slate-50 p-3">
                      <h4 className="text-sm font-semibold text-slate-800">{section.title}</h4>
                      {Object.entries(displayedSoap[section.key] ?? {}).map(([field, value]) => (
                        <div key={field}>
                          <h5 className="text-xs font-medium text-slate-600">{formatLabel(field)}</h5>
                          {Array.isArray(value) ? (
                            value.length ? (
                              <ul className="mt-1 space-y-1">
                                {value.map((item, index) => (
                                  <li key={`${field}-${index}`} className="text-sm text-slate-800">
                                    {typeof item === 'object'
                                      ? item.text
                                      : String(item)}
                                    {item?.source && (
                                      <span className="ml-1 text-xs text-slate-500">({item.source})</span>
                                    )}
                                  </li>
                                ))}
                              </ul>
                            ) : (
                              <p className="text-sm text-slate-400">Not documented</p>
                            )
                          ) : (
                            <p className="whitespace-pre-wrap text-sm text-slate-800">{value || 'Not documented'}</p>
                          )}
                        </div>
                      ))}
                    </section>
                  ))}
                </div>
              )}

              <details className="rounded-lg border border-slate-200 p-3">
                <summary className="cursor-pointer text-sm font-semibold text-slate-700">
                  Original AI-generated SOAP version
                </summary>
                <pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap rounded-md bg-slate-50 p-3 text-xs text-slate-700">
                  {JSON.stringify(note.generated_soap, null, 2)}
                </pre>
              </details>

              {!isEditing && (
                <div className="flex flex-wrap gap-2">
                  {canReview && note.review_status !== 'under_review' && (
                    <Button size="sm" variant="outline" onClick={beginEditing}>
                      <Pencil className="h-4 w-4" />
                      Edit SOAP
                    </Button>
                  )}
                  {canReview && note.review_status === 'draft' && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={markUnderReview}
                      disabled={isSubmitting}
                    >
                      Mark under review
                    </Button>
                  )}
                  {canReview && note.review_status === 'under_review' && (
                    <>
                      <Button size="sm" onClick={approveNote} disabled={isSubmitting}>
                        <CheckCircle2 className="h-4 w-4" />
                        Approve SOAP note
                      </Button>
                      <Button size="sm" variant="outline" onClick={beginEditing}>
                        <Pencil className="h-4 w-4" />
                        Return to edits
                      </Button>
                    </>
                  )}
                  {note.generation_status === 'completed' && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={downloadPdf}
                      disabled={isSubmitting || isOutdated}
                    >
                      <Download className="h-4 w-4" />
                      Export PDF
                    </Button>
                  )}
                  {isOutdated && (
                    <Button
                      size="sm"
                      onClick={() => queueGeneration(true)}
                      disabled={isSubmitting || !hasProcessingApproval}
                    >
                      <RotateCcw className="h-4 w-4" />
                      Regenerate from current source
                    </Button>
                  )}
                </div>
              )}
            </div>
          )}

          {(!note || note.generation_status === 'failed') && (
            <Button
              size="sm"
              onClick={() => queueGeneration(false)}
              disabled={isSubmitting || ACTIVE_STATUSES.includes(note?.generation_status) || !hasProcessingApproval}
            >
              {isSubmitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : note?.generation_status === 'failed' ? (
                <RotateCcw className="h-4 w-4" />
              ) : (
                <WandSparkles className="h-4 w-4" />
              )}
              {note?.generation_status === 'failed' ? 'Retry SOAP generation' : 'Generate SOAP draft'}
            </Button>
          )}

          {notice && (
            <p className="flex items-center gap-2 text-sm text-emerald-700" role="status">
              <CheckCircle2 className="h-4 w-4" />
              {notice}
            </p>
          )}
        </>
      )}

      {error && (
        <p className="flex items-center gap-2 text-sm text-rose-700" role="alert">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </p>
      )}

      {!isLoading && !note && (
        <p className="flex items-center gap-2 text-xs text-slate-500">
          <FileText className="h-4 w-4" />
          No generated SOAP version exists yet.
        </p>
      )}
    </section>
  )
}

export default SoapNotePanel
