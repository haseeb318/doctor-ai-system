import { useState } from 'react'
import Button from '../common/Button'

function toDatetimeLocalValue(isoString) {
  if (!isoString) return ''
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return ''
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

const ALLOWED_NEXT_STATUSES = {
  created: ['created', 'in_progress', 'completed'],
  in_progress: ['in_progress', 'completed'],
  completed: ['completed'],
}

const STATUS_LABELS = {
  created: 'Created',
  in_progress: 'In Progress',
  completed: 'Completed',
}

function ConsultationForm({
  patients,
  doctorId,
  initialValues = null,
  onSubmit,
  onCancel,
  isSubmitting = false,
  submitError = '',
}) {
  const isEditing = Boolean(initialValues)

  const [patientId, setPatientId] = useState(
    initialValues ? String(initialValues.patient_id) : '',
  )
  const [consultationDate, setConsultationDate] = useState(
    initialValues ? toDatetimeLocalValue(initialValues.consultation_date) : '',
  )
  const [chiefComplaint, setChiefComplaint] = useState(
    initialValues?.chief_complaint || '',
  )
  const [status, setStatus] = useState(initialValues?.status || 'created')
  const [errors, setErrors] = useState({})

  const validate = () => {
    const nextErrors = {}
    if (!isEditing && !patientId) nextErrors.patientId = 'Please select a patient.'
    if (!chiefComplaint.trim()) nextErrors.chiefComplaint = 'Chief complaint is required.'
    setErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (!validate()) return

    if (isEditing) {
      const payload = {
        chief_complaint: chiefComplaint.trim(),
        status,
      }
      if (consultationDate) {
        payload.consultation_date = new Date(consultationDate).toISOString()
      }
      await onSubmit(payload)
      return
    }

    await onSubmit({
      patient_id: Number(patientId),
      doctor_id: Number(doctorId),
      chief_complaint: chiefComplaint.trim(),
      status: 'created',
    })
  }

  const allowedStatuses = isEditing
    ? ALLOWED_NEXT_STATUSES[initialValues.status] || ['created', 'in_progress', 'completed']
    : ['created']

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      {submitError && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {submitError}
        </div>
      )}

      <div>
        <label
          htmlFor="consultation-patient"
          className="mb-1.5 block text-sm font-medium text-slate-700"
        >
          Patient{!isEditing && <span className="ml-0.5 text-rose-500">*</span>}
        </label>
        <select
          id="consultation-patient"
          name="patient_id"
          value={patientId}
          disabled={isEditing}
          onChange={(event) => {
            setPatientId(event.target.value)
            if (errors.patientId) setErrors((prev) => ({ ...prev, patientId: '' }))
          }}
          className={`w-full rounded-lg border bg-white px-3.5 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 disabled:bg-slate-50 disabled:text-slate-500 ${
            errors.patientId
              ? 'border-rose-300 focus:border-rose-500 focus:ring-rose-100'
              : 'border-slate-200 focus:border-teal-500 focus:ring-teal-100'
          }`}
        >
          <option value="">Select a patient</option>
          {patients.map((patient) => (
            <option key={patient.id} value={patient.id}>
              {patient.full_name} (ID #{patient.id})
            </option>
          ))}
        </select>
        {errors.patientId && <p className="mt-1 text-xs text-rose-600">{errors.patientId}</p>}
      </div>

      {isEditing && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label
              htmlFor="consultation-date"
              className="mb-1.5 block text-sm font-medium text-slate-700"
            >
              Consultation Date &amp; Time
            </label>
            <input
              id="consultation-date"
              name="consultation_date"
              type="datetime-local"
              value={consultationDate}
              onChange={(event) => setConsultationDate(event.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm text-slate-900 focus:border-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-100"
            />
          </div>

          <div>
            <label
              htmlFor="consultation-status"
              className="mb-1.5 block text-sm font-medium text-slate-700"
            >
              Status
            </label>
            <select
              id="consultation-status"
              name="status"
              value={status}
              onChange={(event) => setStatus(event.target.value)}
              disabled={initialValues.status === 'completed'}
              className="w-full rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm text-slate-900 focus:border-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-100 disabled:bg-slate-50 disabled:text-slate-500"
            >
              {allowedStatuses.map((value) => (
                <option key={value} value={value}>
                  {STATUS_LABELS[value] || value}
                </option>
              ))}
            </select>
          </div>
        </div>
      )}

      <div>
        <label
          htmlFor="chief-complaint"
          className="mb-1.5 block text-sm font-medium text-slate-700"
        >
          Chief Complaint<span className="ml-0.5 text-rose-500">*</span>
        </label>
        <textarea
          id="chief-complaint"
          name="chief_complaint"
          rows={3}
          value={chiefComplaint}
          onChange={(event) => {
            setChiefComplaint(event.target.value)
            if (errors.chiefComplaint) setErrors((prev) => ({ ...prev, chiefComplaint: '' }))
          }}
          placeholder="e.g., Persistent cough for 5 days"
          className={`w-full rounded-lg border bg-white px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 ${
            errors.chiefComplaint
              ? 'border-rose-300 focus:border-rose-500 focus:ring-rose-100'
              : 'border-slate-200 focus:border-teal-500 focus:ring-teal-100'
          }`}
        />
        {errors.chiefComplaint && (
          <p className="mt-1 text-xs text-rose-600">{errors.chiefComplaint}</p>
        )}
      </div>

      <div className="flex justify-end gap-2.5 border-t border-slate-200 pt-4">
        <Button variant="outline" onClick={onCancel} disabled={isSubmitting}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" disabled={isSubmitting}>
          {isSubmitting
            ? isEditing
              ? 'Updating...'
              : 'Creating...'
            : isEditing
              ? 'Save Changes'
              : 'Create Consultation'}
        </Button>
      </div>
    </form>
  )
}

export default ConsultationForm
