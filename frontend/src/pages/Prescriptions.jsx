import { useState } from 'react'
import { Eye, ArrowLeft, AlertTriangle, CheckCircle2, Pill } from 'lucide-react'
import DashboardLayout from '../components/layout/DashboardLayout'
import DataTable from '../components/common/DataTable'
import StatusBadge from '../components/common/StatusBadge'
import Button from '../components/common/Button'
import { useDemoData } from '../hooks/useDemoData'

function Prescriptions() {
  const { prescriptions } = useDemoData()
  const [selectedRx, setSelectedRx] = useState(null)

  const columns = [
    {
      key: 'id',
      header: 'Rx ID',
      cellClassName: 'font-mono text-xs text-slate-500 whitespace-nowrap',
    },
    {
      key: 'patientName',
      header: 'Patient Name',
      render: (row) => <span className="font-medium text-slate-900">{row.patientName}</span>,
    },
    {
      key: 'prescriptionDate',
      header: 'Prescription Date',
      cellClassName: 'whitespace-nowrap text-slate-600',
    },
    {
      key: 'medicineCount',
      header: 'Medicines',
      render: (row) => (
        <span className="inline-flex items-center gap-1.5 text-slate-700">
          <Pill className="h-3.5 w-3.5 text-teal-600" />
          {row.items.length} {row.items.length === 1 ? 'medicine' : 'medicines'}
        </span>
      ),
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
        <Button variant="outline" size="sm" onClick={() => setSelectedRx(row)}>
          <Eye className="h-3.5 w-3.5" />
          View
        </Button>
      ),
    },
  ]

  const itemColumns = [
    {
      key: 'medicineName',
      header: 'Medicine Name',
      render: (item) => <span className="font-medium text-slate-900">{item.medicineName}</span>,
    },
    { key: 'strength', header: 'Strength', cellClassName: 'whitespace-nowrap' },
    { key: 'dosage', header: 'Dosage', cellClassName: 'whitespace-nowrap' },
    { key: 'frequency', header: 'Frequency' },
    { key: 'duration', header: 'Duration', cellClassName: 'whitespace-nowrap' },
    { key: 'route', header: 'Route', cellClassName: 'whitespace-nowrap' },
    { key: 'additionalInstructions', header: 'Additional Instructions' },
  ]

  return (
    <DashboardLayout title="Prescriptions">
      {!selectedRx ? (
        <div className="space-y-6">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Prescriptions</h2>
            <p className="mt-1 text-sm text-slate-500">
              Preview draft and approved prescription records. All medication entries are fictional demonstration data.
            </p>
          </div>

          <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <p>
              <strong>Demonstration Content Only:</strong> Do not use sample entries for clinical care. AI prescription drafting is not active in Step 3.
            </p>
          </div>

          <DataTable
            columns={columns}
            data={prescriptions}
            emptyTitle="No prescriptions available"
            emptyDescription="Sample prescriptions will appear here."
          />
        </div>
      ) : (
        <div className="space-y-6">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <Button variant="outline" size="sm" onClick={() => setSelectedRx(null)}>
              <ArrowLeft className="h-4 w-4" />
              Back to Prescriptions
            </Button>
            <StatusBadge status={selectedRx.status} />
          </div>

          {/* Header Card */}
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <p className="font-mono text-xs text-slate-500">
                  {selectedRx.id} &bull; Consultation {selectedRx.consultationId}
                </p>
                <h2 className="mt-1 text-xl font-bold text-slate-900">
                  {selectedRx.patientName}
                </h2>
                <p className="mt-1 text-sm text-slate-500">
                  Prescription Date: {selectedRx.prescriptionDate}
                </p>
              </div>
              <span className="inline-flex w-fit items-center rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-blue-700">
                Demonstration Prescription — Not Real
              </span>
            </div>

            {selectedRx.status === 'draft' ? (
              <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <p>
                  <strong>DRAFT STATUS:</strong> Requires licensed doctor review and approval before issue.
                </p>
              </div>
            ) : (
              <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                <p>
                  <strong>APPROVED (Demo):</strong> Shown to demonstrate approved prescription styling.
                </p>
              </div>
            )}

            <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">
              <span className="font-medium text-slate-900">General Instructions: </span>
              {selectedRx.instructions}
            </div>
          </div>

          {/* Medication items table */}
          <div className="space-y-3">
            <h3 className="text-base font-semibold text-slate-900">
              Medication Items ({selectedRx.items.length})
            </h3>
            <DataTable
              columns={itemColumns}
              data={selectedRx.items}
              emptyTitle="No medicines listed"
              emptyDescription="This prescription draft has no medication items yet."
            />
          </div>
        </div>
      )}
    </DashboardLayout>
  )
}

export default Prescriptions
