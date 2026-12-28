import { useMemo, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { Plus, Search, Eye } from 'lucide-react'
import DashboardLayout from '../components/layout/DashboardLayout'
import Button from '../components/common/Button'
import DataTable from '../components/common/DataTable'
import StatusBadge from '../components/common/StatusBadge'
import Modal from '../components/common/Modal'
import ConsultationForm from '../components/forms/ConsultationForm'
import { useDemoData } from '../hooks/useDemoData'

function Consultations() {
  const location = useLocation()
  const { patients, consultations, addConsultation } = useDemoData()
  const [searchQuery, setSearchQuery] = useState('')
  const [isNewModalOpen, setIsNewModalOpen] = useState(false)
  const [selectedConsultation, setSelectedConsultation] = useState(() => {
    const viewId = location.state?.viewConsultationId
    return viewId ? consultations.find((c) => c.id === viewId) || null : null
  })
  const [successMessage, setSuccessMessage] = useState('')

  const filteredConsultations = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    if (!query) return consultations
    return consultations.filter(
      (item) =>
        item.id.toLowerCase().includes(query) ||
        item.patientName.toLowerCase().includes(query) ||
        item.doctorName.toLowerCase().includes(query) ||
        item.chiefComplaint.toLowerCase().includes(query) ||
        item.status.toLowerCase().includes(query),
    )
  }, [consultations, searchQuery])

  const handleCreateConsultation = (payload) => {
    const created = addConsultation(payload)
    setIsNewModalOpen(false)
    setSuccessMessage(`Created demonstration consultation ${created.id} for ${created.patientName}.`)
  }

  const columns = [
    {
      key: 'id',
      header: 'ID',
      cellClassName: 'font-mono text-xs text-slate-500 whitespace-nowrap',
    },
    {
      key: 'patientName',
      header: 'Patient Name',
      render: (row) => <span className="font-medium text-slate-900">{row.patientName}</span>,
    },
    {
      key: 'doctorName',
      header: 'Doctor Name',
      cellClassName: 'whitespace-nowrap text-slate-600',
    },
    {
      key: 'consultationDate',
      header: 'Consultation Date',
      cellClassName: 'whitespace-nowrap text-slate-600',
    },
    {
      key: 'chiefComplaint',
      header: 'Chief Complaint',
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: 'action',
      header: 'Action',
      className: 'text-right',
      cellClassName: 'text-right whitespace-nowrap',
      render: (row) => (
        <Button variant="outline" size="sm" onClick={() => setSelectedConsultation(row)}>
          <Eye className="h-3.5 w-3.5" />
          View
        </Button>
      ),
    },
  ]

  return (
    <DashboardLayout title="Consultations">
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Consultations</h2>
            <p className="mt-1 text-sm text-slate-500">
              Track demonstration doctor–patient visits and intake complaints. Audio recording and transcription will be added in later steps.
            </p>
          </div>
          <Button variant="primary" onClick={() => setIsNewModalOpen(true)}>
            <Plus className="h-4 w-4" />
            New Consultation
          </Button>
        </div>

        {successMessage && (
          <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
            <span>{successMessage}</span>
            <button
              type="button"
              onClick={() => setSuccessMessage('')}
              className="text-xs font-medium underline cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Search toolbar */}
        <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center sm:justify-between">
          <div className="relative w-full sm:max-w-sm">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              placeholder="Search by patient, doctor, complaint, or status..."
              className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-100"
            />
          </div>
          <p className="text-xs text-slate-500">
            Showing <span className="font-semibold text-slate-700">{filteredConsultations.length}</span> of{' '}
            <span className="font-semibold text-slate-700">{consultations.length}</span> demo consultations
          </p>
        </div>

        <DataTable
          columns={columns}
          data={filteredConsultations}
          emptyTitle="No matching consultations found"
          emptyDescription="Adjust your search term or create a new demonstration consultation."
        />
      </div>

      {/* New Consultation Modal */}
      <Modal
        isOpen={isNewModalOpen}
        onClose={() => setIsNewModalOpen(false)}
        title="New Consultation"
        subtitle="Select a demonstration patient and record the chief complaint."
      >
        <ConsultationForm
          patients={patients}
          onSubmit={handleCreateConsultation}
          onCancel={() => setIsNewModalOpen(false)}
        />
      </Modal>

      {/* View Consultation Modal */}
      <Modal
        isOpen={Boolean(selectedConsultation)}
        onClose={() => setSelectedConsultation(null)}
        title={selectedConsultation ? `Consultation ${selectedConsultation.id}` : 'Consultation'}
        subtitle="Demonstration consultation summary"
      >
        {selectedConsultation && (
          <div className="space-y-4 text-sm">
            <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-4 py-3">
              <div>
                <p className="font-semibold text-slate-900">{selectedConsultation.patientName}</p>
                <p className="text-xs text-slate-500">
                  {selectedConsultation.doctorName} &bull; {selectedConsultation.consultationDate}
                </p>
              </div>
              <StatusBadge status={selectedConsultation.status} />
            </div>

            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Chief Complaint
              </p>
              <p className="mt-1 text-slate-900">{selectedConsultation.chiefComplaint}</p>
            </div>

            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Intake Notes
              </p>
              <p className="mt-1 rounded-lg border border-slate-200 bg-white p-3 text-slate-700">
                {selectedConsultation.notes}
              </p>
            </div>
          </div>
        )}
      </Modal>
    </DashboardLayout>
  )
}

export default Consultations
