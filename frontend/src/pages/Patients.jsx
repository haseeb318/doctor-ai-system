import { useMemo, useState } from 'react'
import { Plus, Search, Eye } from 'lucide-react'
import DashboardLayout from '../components/layout/DashboardLayout'
import Button from '../components/common/Button'
import DataTable from '../components/common/DataTable'
import Modal from '../components/common/Modal'
import PatientForm from '../components/forms/PatientForm'
import { useDemoData } from '../hooks/useDemoData'

function Patients() {
  const { patients, addPatient } = useDemoData()
  const [searchQuery, setSearchQuery] = useState('')
  const [isAddModalOpen, setIsAddModalOpen] = useState(false)
  const [selectedPatient, setSelectedPatient] = useState(null)
  const [successMessage, setSuccessMessage] = useState('')

  const filteredPatients = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    if (!query) return patients
    return patients.filter(
      (patient) =>
        patient.id.toLowerCase().includes(query) ||
        patient.fullName.toLowerCase().includes(query) ||
        patient.phone.toLowerCase().includes(query) ||
        patient.gender.toLowerCase().includes(query),
    )
  }, [patients, searchQuery])

  const handleAddPatient = (payload) => {
    const created = addPatient(payload)
    setIsAddModalOpen(false)
    setSuccessMessage(`Added ${created.fullName} (${created.id}) to temporary demo state.`)
  }

  const columns = [
    {
      key: 'id',
      header: 'Patient ID',
      cellClassName: 'font-mono text-xs text-slate-500 whitespace-nowrap',
    },
    {
      key: 'fullName',
      header: 'Patient Name',
      render: (row) => <span className="font-medium text-slate-900">{row.fullName}</span>,
    },
    {
      key: 'age',
      header: 'Age',
      cellClassName: 'whitespace-nowrap',
    },
    {
      key: 'gender',
      header: 'Gender',
      cellClassName: 'whitespace-nowrap',
    },
    {
      key: 'phone',
      header: 'Phone',
      cellClassName: 'whitespace-nowrap text-slate-600',
    },
    {
      key: 'action',
      header: 'Action',
      className: 'text-right',
      cellClassName: 'text-right whitespace-nowrap',
      render: (row) => (
        <Button variant="outline" size="sm" onClick={() => setSelectedPatient(row)}>
          <Eye className="h-3.5 w-3.5" />
          View
        </Button>
      ),
    },
  ]

  return (
    <DashboardLayout title="Patients">
      <div className="space-y-6">
        {/* Header */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Patient Directory</h2>
            <p className="mt-1 text-sm text-slate-500">
              Manage demonstration patient profiles. All records shown here are fictional placeholders.
            </p>
          </div>
          <Button variant="primary" onClick={() => setIsAddModalOpen(true)}>
            <Plus className="h-4 w-4" />
            Add Patient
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
              placeholder="Search by ID, name, gender, or phone..."
              className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-100"
            />
          </div>
          <p className="text-xs text-slate-500">
            Showing <span className="font-semibold text-slate-700">{filteredPatients.length}</span> of{' '}
            <span className="font-semibold text-slate-700">{patients.length}</span> demo patients
          </p>
        </div>

        {/* Table */}
        <DataTable
          columns={columns}
          data={filteredPatients}
          emptyTitle="No matching patients found"
          emptyDescription={
            searchQuery
              ? 'Try clearing your search term or searching with a different keyword.'
              : 'Click "Add Patient" to create a demonstration patient profile.'
          }
        />
      </div>

      {/* Add Patient Modal */}
      <Modal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        title="Add Patient"
        subtitle="Create a new demonstration patient record in frontend state."
      >
        <PatientForm
          onSubmit={handleAddPatient}
          onCancel={() => setIsAddModalOpen(false)}
        />
      </Modal>

      {/* View Patient Details Modal */}
      <Modal
        isOpen={Boolean(selectedPatient)}
        onClose={() => setSelectedPatient(null)}
        title={selectedPatient ? selectedPatient.fullName : 'Patient Details'}
        subtitle={selectedPatient ? `Patient ID: ${selectedPatient.id} (Demo Record)` : ''}
      >
        {selectedPatient && (
          <dl className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Date of Birth</dt>
              <dd className="mt-1 text-slate-900">{selectedPatient.dateOfBirth}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Age / Gender</dt>
              <dd className="mt-1 text-slate-900">
                {selectedPatient.age} yrs &bull; {selectedPatient.gender}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Phone</dt>
              <dd className="mt-1 text-slate-900">{selectedPatient.phone}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Email</dt>
              <dd className="mt-1 text-slate-900">{selectedPatient.email || '—'}</dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Address</dt>
              <dd className="mt-1 text-slate-900">{selectedPatient.address || '—'}</dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Allergies</dt>
              <dd className="mt-1 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-amber-900">
                {selectedPatient.allergies || 'None reported'}
              </dd>
            </div>
          </dl>
        )}
      </Modal>
    </DashboardLayout>
  )
}

export default Patients
