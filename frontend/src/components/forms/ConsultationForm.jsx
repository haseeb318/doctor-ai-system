import { useState } from 'react'
import Button from '../common/Button'

function ConsultationForm({ patients, onSubmit, onCancel }) {
  const [patientId, setPatientId] = useState('')
  const [chiefComplaint, setChiefComplaint] = useState('')
  const [notes, setNotes] = useState('')
  const [errors, setErrors] = useState({})

  const validate = () => {
    const nextErrors = {}
    if (!patientId) {
      nextErrors.patientId = 'Please select a patient.'
    }
    if (!chiefComplaint.trim()) {
      nextErrors.chiefComplaint = 'Chief complaint is required.'
    }
    setErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  const handleSubmit = (event) => {
    event.preventDefault()
    if (!validate()) return

    const selectedPatient = patients.find((p) => p.id === patientId)
    onSubmit({
      patientId,
      patientName: selectedPatient ? selectedPatient.fullName : 'Unknown Patient',
      chiefComplaint: chiefComplaint.trim(),
      notes: notes.trim(),
    })
    setPatientId('')
    setChiefComplaint('')
    setNotes('')
    setErrors({})
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
        Demonstration only: consultations created here stay in browser state until backend APIs are connected.
      </div>

      <div>
        <label
          htmlFor="consultation-patient"
          className="mb-1.5 block text-sm font-medium text-slate-700"
        >
          Patient<span className="ml-0.5 text-rose-500">*</span>
        </label>
        <select
          id="consultation-patient"
          name="patientId"
          value={patientId}
          onChange={(event) => {
            setPatientId(event.target.value)
            if (errors.patientId) setErrors((prev) => ({ ...prev, patientId: '' }))
          }}
          className={`w-full rounded-lg border bg-white px-3.5 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 ${
            errors.patientId
              ? 'border-rose-300 focus:border-rose-500 focus:ring-rose-100'
              : 'border-slate-200 focus:border-teal-500 focus:ring-teal-100'
          }`}
        >
          <option value="">Select a demonstration patient</option>
          {patients.map((patient) => (
            <option key={patient.id} value={patient.id}>
              {patient.fullName} ({patient.id})
            </option>
          ))}
        </select>
        {errors.patientId && <p className="mt-1 text-xs text-rose-600">{errors.patientId}</p>}
      </div>

      <div>
        <label
          htmlFor="chief-complaint"
          className="mb-1.5 block text-sm font-medium text-slate-700"
        >
          Chief Complaint<span className="ml-0.5 text-rose-500">*</span>
        </label>
        <textarea
          id="chief-complaint"
          name="chiefComplaint"
          rows={2}
          value={chiefComplaint}
          onChange={(event) => {
            setChiefComplaint(event.target.value)
            if (errors.chiefComplaint) setErrors((prev) => ({ ...prev, chiefComplaint: '' }))
          }}
          placeholder="e.g., Follow-up for recurring headache"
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

      <div>
        <label
          htmlFor="consultation-notes"
          className="mb-1.5 block text-sm font-medium text-slate-700"
        >
          Consultation Notes (optional)
        </label>
        <textarea
          id="consultation-notes"
          name="notes"
          rows={3}
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          placeholder="Optional intake context or visit notes (placeholder only)"
          className="w-full rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-100"
        />
      </div>

      <div className="flex justify-end gap-2.5 border-t border-slate-200 pt-4">
        <Button variant="outline" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" variant="primary">
          Create Consultation (Demo)
        </Button>
      </div>
    </form>
  )
}

export default ConsultationForm
