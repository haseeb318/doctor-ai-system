import { useState } from 'react'
import { Eye, AlertTriangle, CheckCircle2, ArrowLeft } from 'lucide-react'
import DashboardLayout from '../components/layout/DashboardLayout'
import DataTable from '../components/common/DataTable'
import StatusBadge from '../components/common/StatusBadge'
import Button from '../components/common/Button'
import { useDemoData } from '../hooks/useDemoData'

const soapSections = [
  { key: 'subjective', label: 'Subjective', badge: 'S', accent: 'bg-teal-50 text-teal-700 border-teal-200' },
  { key: 'objective', label: 'Objective', badge: 'O', accent: 'bg-blue-50 text-blue-700 border-blue-200' },
  { key: 'assessment', label: 'Assessment', badge: 'A', accent: 'bg-indigo-50 text-indigo-700 border-indigo-200' },
  { key: 'plan', label: 'Plan', badge: 'P', accent: 'bg-slate-100 text-slate-700 border-slate-200' },
]

function ClinicalNotes() {
  const { clinicalNotes } = useDemoData()
  const [selectedNote, setSelectedNote] = useState(null)

  const columns = [
    {
      key: 'id',
      header: 'Note ID',
      cellClassName: 'font-mono text-xs text-slate-500 whitespace-nowrap',
    },
    {
      key: 'patientName',
      header: 'Patient Name',
      render: (row) => <span className="font-medium text-slate-900">{row.patientName}</span>,
    },
    {
      key: 'consultationDate',
      header: 'Consultation Date',
      cellClassName: 'whitespace-nowrap text-slate-600',
    },
    {
      key: 'status',
      header: 'Note Status',
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: 'lastUpdated',
      header: 'Last Updated',
      cellClassName: 'whitespace-nowrap text-slate-500 text-xs',
    },
    {
      key: 'action',
      header: 'Action',
      className: 'text-right',
      cellClassName: 'text-right whitespace-nowrap',
      render: (row) => (
        <Button variant="outline" size="sm" onClick={() => setSelectedNote(row)}>
          <Eye className="h-3.5 w-3.5" />
          View
        </Button>
      ),
    },
  ]

  return (
    <DashboardLayout title="Clinical Notes">
      {!selectedNote ? (
        <div className="space-y-6">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Clinical Notes (SOAP)</h2>
            <p className="mt-1 text-sm text-slate-500">
              Preview structured SOAP note drafts and approved samples. All content below is fictional placeholder text and not real patient information.
            </p>
          </div>

          <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <p>
              <strong>Clinical Safety Notice:</strong> AI-generated SOAP notes are not implemented yet. Any draft note in future versions will require explicit physician review and approval before being finalized.
            </p>
          </div>

          <DataTable
            columns={columns}
            data={clinicalNotes}
            emptyTitle="No clinical notes available"
            emptyDescription="Demonstration SOAP notes will appear here."
          />
        </div>
      ) : (
        <div className="space-y-6">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <Button variant="outline" size="sm" onClick={() => setSelectedNote(null)}>
              <ArrowLeft className="h-4 w-4" />
              Back to Notes List
            </Button>
            <StatusBadge status={selectedNote.status} />
          </div>

          {/* Note Header */}
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <p className="font-mono text-xs text-slate-500">
                  {selectedNote.id} &bull; Consultation {selectedNote.consultationId}
                </p>
                <h2 className="mt-1 text-xl font-bold text-slate-900">
                  {selectedNote.patientName}
                </h2>
                <p className="mt-1 text-sm text-slate-500">
                  Consultation Date: {selectedNote.consultationDate} &bull; Last Updated: {selectedNote.lastUpdated}
                </p>
              </div>
              <span className="inline-flex w-fit items-center rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-blue-700">
                Placeholder Content — Demo Only
              </span>
            </div>

            {selectedNote.status === 'draft' ? (
              <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <p>
                  This note is a <strong>DRAFT</strong> and has <strong>not</strong> been clinically approved. Editing and approval workflows will be wired to the backend in a later step.
                </p>
              </div>
            ) : (
              <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                <p>
                  This demonstration record illustrates the visual appearance of an <strong>Approved</strong> clinical note.
                </p>
              </div>
            )}
          </div>

          {/* 4 SOAP Sections */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {soapSections.map(({ key, label, badge, accent }) => (
              <section
                key={key}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
              >
                <div className="mb-3 flex items-center gap-2.5">
                  <span
                    className={`flex h-7 w-7 items-center justify-center rounded-md border text-xs font-bold ${accent}`}
                  >
                    {badge}
                  </span>
                  <h3 className="text-base font-semibold text-slate-900">{label}</h3>
                </div>
                <p className="text-sm leading-relaxed text-slate-700">{selectedNote[key]}</p>
              </section>
            ))}
          </div>
        </div>
      )}
    </DashboardLayout>
  )
}

export default ClinicalNotes
