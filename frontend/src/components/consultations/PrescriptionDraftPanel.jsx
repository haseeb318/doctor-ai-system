import { useCallback, useEffect, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Download,
  Loader2,
  Pencil,
  Pill,
  Save,
  WandSparkles,
  XCircle,
} from 'lucide-react'
import Button from '../common/Button'
import prescriptionService from '../../services/prescriptionService'

function formatStatus(status) {
  return status ? status.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase()) : ''
}

function PrescriptionDraftPanel({ consultationId, refreshKey }) {
  const [prescriptions, setPrescriptions] = useState([])
  const [selected, setSelected] = useState(null)
  const [loadedConsultationId, setLoadedConsultationId] = useState(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isEditing, setIsEditing] = useState(false)
  const [isAddingItem, setIsAddingItem] = useState(false)
  const [newItem, setNewItem] = useState({
    medicine_name: '',
    strength: '',
    dosage: '',
    route: '',
    frequency: '',
    duration: '',
    quantity: '',
    additional_instructions: '',
  })
  const [draft, setDraft] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const isLoading = loadedConsultationId !== consultationId

  const loadPrescriptions = useCallback(async () => {
    const items = await prescriptionService.listByConsultation(consultationId)
    setPrescriptions(items)
    setSelected((current) => {
      if (!current) return items[0] || null
      return items.find((item) => item.id === current.id) || items[0] || null
    })
  }, [consultationId])

  useEffect(() => {
    let isCurrent = true
    prescriptionService
      .listByConsultation(consultationId)
      .then((items) => {
        if (!isCurrent) return
        setPrescriptions(items)
        setSelected(items[0] || null)
        setError('')
      })
      .catch((loadError) => {
        if (isCurrent) setError(loadError.message || 'Unable to load prescription history.')
      })
      .finally(() => {
        if (isCurrent) setLoadedConsultationId(consultationId)
      })
    return () => {
      isCurrent = false
    }
  }, [consultationId, refreshKey])

  const hasActiveGeneration = prescriptions.some(
    (prescription) => ['pending', 'processing'].includes(prescription.generation_status),
  )

  useEffect(() => {
    if (!hasActiveGeneration) return undefined
    const intervalId = window.setInterval(() => {
      loadPrescriptions().catch((loadError) => {
        setError(loadError.message || 'Unable to refresh prescription generation status.')
      })
    }, 2000)
    return () => window.clearInterval(intervalId)
  }, [hasActiveGeneration, loadPrescriptions])

  const generate = async () => {
    setIsSubmitting(true)
    setError('')
    setNotice('')
    try {
      const created = await prescriptionService.generateForConsultation(consultationId)
      await loadPrescriptions()
      const refreshed = await prescriptionService.getById(created.id)
      setSelected(refreshed)
      setNotice(
        refreshed.generation_status === 'completed'
          ? 'AI prescription draft generated. Review every medication order.'
          : 'Prescription draft queued. Review every medication order when generation completes.',
      )
    } catch (requestError) {
      setError(requestError.message || 'Unable to generate prescription draft.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const beginEditing = () => {
    setDraft({
      instructions: selected.instructions || '',
      items: (selected.items || []).map((item) => ({
        id: item.id,
        medicine_name: item.medicine_name || '',
        strength: item.strength || '',
        dosage: item.dosage || '',
        route: item.route || '',
        frequency: item.frequency || '',
        duration: item.duration || '',
        quantity: item.quantity || '',
        additional_instructions: item.additional_instructions || '',
      })),
    })
    setIsEditing(true)
  }

  const updateItem = (index, field, value) => {
    setDraft((current) => ({
      ...current,
      items: current.items.map((item, itemIndex) =>
        itemIndex === index ? { ...item, [field]: value } : item,
      ),
    }))
  }

  const saveDraft = async () => {
    setIsSubmitting(true)
    setError('')
    try {
      await prescriptionService.update(selected.id, {
        instructions: draft.instructions.trim() || null,
      })
      for (const item of draft.items) {
        await prescriptionService.updateItem(selected.id, item.id, {
          medicine_name: item.medicine_name.trim() || null,
          strength: item.strength.trim() || null,
          dosage: item.dosage.trim() || null,
          route: item.route.trim() || null,
          frequency: item.frequency.trim() || null,
          duration: item.duration.trim() || null,
          quantity: item.quantity.trim() || null,
          additional_instructions: item.additional_instructions.trim() || null,
        })
      }
      const refreshed = await prescriptionService.getById(selected.id)
      setSelected(refreshed)
      await loadPrescriptions()
      setIsEditing(false)
      setDraft(null)
      setNotice('Doctor corrections saved; the original AI draft is preserved.')
    } catch (saveError) {
      setError(saveError.message || 'Unable to save prescription corrections.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const addDoctorOrder = async (event) => {
    event.preventDefault()
    if (!newItem.medicine_name.trim()) {
      setError('Enter the medication explicitly ordered by the doctor.')
      return
    }
    setIsSubmitting(true)
    setError('')
    try {
      const added = await prescriptionService.addItem(selected.id, {
        ...newItem,
        medicine_name: newItem.medicine_name.trim(),
        strength: newItem.strength.trim() || null,
        dosage: newItem.dosage.trim() || null,
        route: newItem.route.trim() || null,
        frequency: newItem.frequency.trim() || null,
        duration: newItem.duration.trim() || null,
        quantity: newItem.quantity.trim() || null,
        additional_instructions: newItem.additional_instructions.trim() || null,
        source_text: 'Entered directly by doctor',
      })
      const refreshed = await prescriptionService.getById(selected.id)
      setSelected(refreshed)
      await loadPrescriptions()
      setIsAddingItem(false)
      setNewItem({
        medicine_name: '',
        strength: '',
        dosage: '',
        route: '',
        frequency: '',
        duration: '',
        quantity: '',
        additional_instructions: '',
      })
      setNotice(`Doctor-entered order added${added?.id ? ` (#${added.id})` : ''}. Review all fields before approval.`)
    } catch (addError) {
      setError(addError.message || 'Unable to add the doctor-entered medication order.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const markUnderReview = async () => {
    setIsSubmitting(true)
    setError('')
    try {
      const updated = await prescriptionService.markUnderReview(selected.id)
      setSelected(updated)
      await loadPrescriptions()
      setNotice('Prescription marked under review.')
    } catch (reviewError) {
      setError(reviewError.message || 'Unable to mark prescription under review.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const approve = async () => {
    if (!window.confirm('Approve this prescription? Missing information must be resolved first.')) return
    setIsSubmitting(true)
    setError('')
    try {
      const updated = await prescriptionService.approve(selected.id)
      setSelected(updated)
      await loadPrescriptions()
      setNotice('Prescription approved and locked.')
    } catch (approvalError) {
      setError(approvalError.message || 'Unable to approve prescription.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const reject = async () => {
    const reason = window.prompt('Optional rejection reason:')
    if (reason === null) return
    setIsSubmitting(true)
    setError('')
    try {
      const updated = await prescriptionService.reject(selected.id, reason)
      setSelected(updated)
      await loadPrescriptions()
      setNotice('Prescription rejected.')
    } catch (rejectError) {
      setError(rejectError.message || 'Unable to reject prescription.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const downloadPdf = async () => {
    setIsSubmitting(true)
    setError('')
    try {
      const blob = await prescriptionService.downloadPdf(selected.id)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `prescription-${selected.id}.pdf`
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    } catch (downloadError) {
      setError(downloadError.message || 'Unable to download prescription PDF.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const isGenerating = ['pending', 'processing'].includes(selected?.generation_status)
  const editable =
    !selected?.is_outdated &&
    selected?.generation_status === 'completed' &&
    (selected?.status === 'draft' || selected?.status === 'under_review')

  const warnings = (selected?.items || []).flatMap((item) => {
    const name = item.medicine_name || 'Unclear medication name'
    const values = []
    if (!item.medicine_name) values.push(`${name}: medication name is unclear`)
    if (!item.dosage) values.push(`${name}: missing dosage`)
    if (!item.frequency) values.push(`${name}: missing frequency`)
    if (!item.route) values.push(`${name}: missing route`)
    if (!item.duration) values.push(`${name}: missing duration`)
    if (!item.quantity) values.push(`${name}: missing quantity`)
    return values
  })

  return (
    <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold text-slate-900">Prescription Drafting</h3>
          <p className="mt-1 text-xs text-slate-500">
            Gemini only organizes explicit doctor medication orders. Every draft requires doctor review.
          </p>
        </div>
        <Button size="sm" onClick={generate} disabled={isSubmitting || hasActiveGeneration}>
          {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <WandSparkles className="h-4 w-4" />}
          {selected?.generation_status === 'failed'
            ? 'Retry Prescription Draft'
            : prescriptions.length
              ? 'Generate Another Draft'
              : 'Generate Prescription'}
        </Button>
      </div>

      {isLoading ? (
        <p className="flex items-center gap-2 text-sm text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" /> Loading prescription history...
        </p>
      ) : prescriptions.length === 0 ? (
        <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-600">
          No prescription drafts exist for this consultation.
        </p>
      ) : (
        <>
          <div className="flex flex-wrap gap-2">
            {prescriptions.map((prescription) => (
              <button
                key={prescription.id}
                type="button"
                onClick={() => {
                  setSelected(prescription)
                  setIsEditing(false)
                  setDraft(null)
                }}
                className={`rounded-md border px-2.5 py-1.5 text-xs ${
                  selected?.id === prescription.id
                    ? 'border-teal-600 bg-teal-50 text-teal-800'
                    : 'border-slate-200 text-slate-600'
                }`}
              >
                Rx #{prescription.id} · {formatStatus(prescription.status)}
              </button>
            ))}
          </div>

          {selected && (
            <div className="space-y-4">
              {selected.status === 'draft' && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  <strong>AI-GENERATED DRAFT — NOT A VALID APPROVED PRESCRIPTION</strong>
                </div>
              )}

              {isGenerating && (
                <p className="flex items-center gap-2 rounded-lg border border-blue-200 bg-blue-50 p-3 text-sm text-blue-900" role="status">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  {selected.generation_status === 'pending'
                    ? 'Prescription generation pending...'
                    : 'Generating prescription draft...'}
                </p>
              )}
              {selected.generation_status === 'failed' && (
                <p className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800" role="alert">
                  {selected.generation_error || 'Prescription generation failed. Generate a new draft to retry.'}
                </p>
              )}
              {selected.is_outdated && (
                <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950" role="alert">
                  This AI draft is outdated because its source data changed. Generate a new draft before reviewing or exporting it.
                </p>
              )}

              {warnings.length > 0 && (
                <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950" role="alert">
                  <div className="mb-1 font-semibold">Incomplete prescription fields</div>
                  <ul className="list-disc space-y-1 pl-5">
                    {warnings.map((warning) => <li key={warning}>{warning}</li>)}
                  </ul>
                </div>
              )}

              {isEditing && draft ? (
                <div className="space-y-3">
                  <label className="block text-sm font-medium text-slate-700">
                    General instructions
                    <textarea
                      rows={2}
                      value={draft.instructions}
                      onChange={(event) =>
                        setDraft((current) => ({ ...current, instructions: event.target.value }))
                      }
                      className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
                    />
                  </label>
                  {draft.items.map((item, index) => (
                    <section key={item.id} className="grid gap-2 rounded-lg bg-slate-50 p-3 sm:grid-cols-2">
                      {[
                        ['medicine_name', 'Medication name'],
                        ['strength', 'Strength'],
                        ['dosage', 'Dosage'],
                        ['route', 'Route'],
                        ['frequency', 'Frequency'],
                        ['duration', 'Duration'],
                        ['quantity', 'Quantity'],
                        ['additional_instructions', 'Additional instructions'],
                      ].map(([field, label]) => (
                        <label key={field} className="text-xs font-medium text-slate-600">
                          {label}
                          <input
                            value={item[field]}
                            onChange={(event) => updateItem(index, field, event.target.value)}
                            className="mt-1 w-full rounded-md border border-slate-200 px-2 py-1.5 text-sm"
                          />
                        </label>
                      ))}
                    </section>
                  ))}
                  {draft.items.length === 0 && (
                    <p className="text-sm text-slate-500">No medication items were identified.</p>
                  )}
                  <div className="flex gap-2">
                    <Button size="sm" onClick={saveDraft} disabled={isSubmitting}>
                      <Save className="h-4 w-4" /> Save draft
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => setIsEditing(false)}>
                      Cancel
                    </Button>
                  </div>
                </div>
              ) : (
                <>
                  {editable && selected.source_transcript_id && (
                    <div className="space-y-3 rounded-lg border border-teal-200 bg-teal-50 p-3">
                      <div>
                        <h4 className="text-sm font-semibold text-teal-950">
                          Add an explicit doctor order
                        </h4>
                        <p className="mt-1 text-xs text-teal-900">
                          Use this when Gemini found no order or missed an order. Enter only
                          medication details explicitly directed by the doctor; leave unknown
                          fields blank.
                        </p>
                      </div>
                      {isAddingItem ? (
                        <form onSubmit={addDoctorOrder} className="space-y-3">
                          <div className="grid gap-2 sm:grid-cols-2">
                            {[
                              ['medicine_name', 'Medication name'],
                              ['strength', 'Strength'],
                              ['dosage', 'Dosage'],
                              ['route', 'Route'],
                              ['frequency', 'Frequency'],
                              ['duration', 'Duration'],
                              ['quantity', 'Quantity'],
                              ['additional_instructions', 'Additional instructions'],
                            ].map(([field, label]) => (
                              <label key={field} className="text-xs font-medium text-slate-700">
                                {label}{field === 'medicine_name' ? ' *' : ''}
                                <input
                                  required={field === 'medicine_name'}
                                  value={newItem[field]}
                                  onChange={(event) =>
                                    setNewItem((current) => ({
                                      ...current,
                                      [field]: event.target.value,
                                    }))
                                  }
                                  className="mt-1 w-full rounded-md border border-slate-200 bg-white px-2 py-1.5 text-sm"
                                />
                              </label>
                            ))}
                          </div>
                          <div className="flex gap-2">
                            <Button type="submit" size="sm" disabled={isSubmitting}>
                              {isSubmitting ? 'Adding...' : 'Add doctor-entered order'}
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={() => setIsAddingItem(false)}
                              disabled={isSubmitting}
                            >
                              Cancel
                            </Button>
                          </div>
                        </form>
                      ) : (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => setIsAddingItem(true)}
                        >
                          Add medication order
                        </Button>
                      )}
                    </div>
                  )}
                  <p className="text-sm text-slate-700">
                    <strong>General instructions:</strong> {selected.instructions || 'None'}
                  </p>
                  {selected.items?.length ? (
                    <div className="grid gap-3 md:grid-cols-2">
                      {selected.items.map((item) => (
                        <article key={item.id} className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                          <h4 className="flex items-center gap-2 font-semibold text-slate-900">
                            <Pill className="h-4 w-4 text-teal-700" />
                            {item.medicine_name || 'Unclear medication name'}
                          </h4>
                          <dl className="mt-2 grid gap-1 text-xs text-slate-700">
                            {[
                              ['Strength', item.strength],
                              ['Dosage', item.dosage],
                              ['Route', item.route],
                              ['Frequency', item.frequency],
                              ['Duration', item.duration],
                              ['Quantity', item.quantity],
                              ['Instructions', item.additional_instructions],
                            ].map(([label, value]) => (
                              <div key={label} className="grid grid-cols-[6rem_1fr]">
                                <dt className="text-slate-500">{label}</dt>
                                <dd>{value || 'Not documented'}</dd>
                              </div>
                            ))}
                          </dl>
                          {item.source_text && (
                            <p className="mt-2 text-xs text-slate-500">
                              Source: {item.source_text}
                            </p>
                          )}
                        </article>
                      ))}
                    </div>
                  ) : (
                    <p className="text-sm text-slate-500">No medication orders were identified.</p>
                  )}
                  {selected.original_ai_data && (
                    <details className="rounded-lg border border-slate-200 p-3">
                      <summary className="cursor-pointer text-sm font-semibold text-slate-700">
                        Original AI-generated prescription
                      </summary>
                      <pre className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap text-xs">
                        {JSON.stringify(selected.original_ai_data, null, 2)}
                      </pre>
                    </details>
                  )}
                  <div className="flex flex-wrap gap-2">
                    {editable && (
                      <>
                        <Button size="sm" variant="outline" onClick={beginEditing}>
                          <Pencil className="h-4 w-4" /> Edit prescription
                        </Button>
                        {selected.status === 'draft' && (
                          <Button size="sm" variant="outline" onClick={markUnderReview} disabled={isSubmitting}>
                            Mark under review
                          </Button>
                        )}
                        {selected.status === 'under_review' && (
                          <Button size="sm" onClick={approve} disabled={isSubmitting}>
                            <CheckCircle2 className="h-4 w-4" /> Approve prescription
                          </Button>
                        )}
                        <Button size="sm" variant="danger" onClick={reject} disabled={isSubmitting}>
                          <XCircle className="h-4 w-4" /> Reject
                        </Button>
                      </>
                    )}
                    {['draft', 'under_review', 'approved'].includes(selected.status) && (
                      <Button size="sm" variant="outline" onClick={downloadPdf} disabled={isSubmitting}>
                        <Download className="h-4 w-4" /> Download PDF
                      </Button>
                    )}
                    {selected.status === 'approved' && (
                      <span className="flex items-center gap-1.5 text-xs font-medium text-emerald-700">
                        <CheckCircle2 className="h-4 w-4" /> Approved
                      </span>
                    )}
                  </div>
                </>
              )}
            </div>
          )}
        </>
      )}

      {notice && (
        <p className="flex items-center gap-2 text-sm text-emerald-700" role="status">
          <CheckCircle2 className="h-4 w-4" /> {notice}
        </p>
      )}
      {error && (
        <p className="flex items-center gap-2 text-sm text-rose-700" role="alert">
          <AlertCircle className="h-4 w-4 shrink-0" /> {error}
        </p>
      )}
    </section>
  )
}

export default PrescriptionDraftPanel
