import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Users,
  ClipboardList,
  FileClock,
  Pill,
  Plus,
  Eye,
  FileText,
  CheckCircle2,
  CalendarClock,
} from 'lucide-react'
import DashboardLayout from '../components/layout/DashboardLayout'
import StatCard from '../components/common/StatCard'
import DataTable from '../components/common/DataTable'
import StatusBadge from '../components/common/StatusBadge'
import Button from '../components/common/Button'
import Modal from '../components/common/Modal'
import ConsultationForm from '../components/forms/ConsultationForm'
import { currentDoctor, recentActivities } from '../data/mockData'
import { useDemoData } from '../hooks/useDemoData'

const activityIcons = {
  note: { icon: FileText, color: 'bg-amber-50 text-amber-600' },
  prescription: { icon: Pill, color: 'bg-blue-50 text-blue-600' },
  approved: { icon: CheckCircle2, color: 'bg-emerald-50 text-emerald-600' },
  consultation: { icon: CalendarClock, color: 'bg-teal-50 text-teal-600' },
}

function Dashboard() {
  const navigate = useNavigate()
  const { patients, consultations, clinicalNotes, prescriptions, addConsultation } = useDemoData()
  const [isModalOpen, setIsModalOpen] = useState(false)
  const [bannerMessage, setBannerMessage] = useState('')

  const pendingNotesCount = clinicalNotes.filter((n) => n.status === 'draft').length

  const handleCreateConsultation = (payload) => {
    const created = addConsultation(payload)
    setIsModalOpen(false)
    setBannerMessage(`Added demonstration consultation ${created.id} for ${created.patientName}.`)
  }

  const columns = [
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
        <Button
          variant="outline"
          size="sm"
          onClick={() => navigate('/consultations', { state: { viewConsultationId: row.id } })}
        >
          <Eye className="h-3.5 w-3.5" />
          View
        </Button>
      ),
    },
  ]

  return (
    <DashboardLayout title="Dashboard">
      <div className="space-y-6">
        {/* Welcome banner */}
        <section className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="mb-2 inline-flex items-center rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-blue-700">
              Demonstration Data — UI Preview Only
            </div>
            <h2 className="text-xl font-bold text-slate-900 sm:text-2xl">
              Welcome back, {currentDoctor.fullName}
            </h2>
            <p className="mt-1 max-w-2xl text-sm text-slate-600">
              AI-assisted clinical documentation and prescription drafting workspace. Review consultation records, SOAP drafts, and sample prescriptions below.
            </p>
          </div>
          <Button variant="primary" size="lg" onClick={() => setIsModalOpen(true)}>
            <Plus className="h-4 w-4" />
            New Consultation
          </Button>
        </section>

        {bannerMessage && (
          <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
            <span>{bannerMessage}</span>
            <button
              type="button"
              onClick={() => setBannerMessage('')}
              className="text-xs font-medium underline cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Stats cards */}
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            title="Total Patients"
            value={patients.length}
            subtitle="Demo records"
            icon={Users}
            accent="teal"
          />
          <StatCard
            title="Total Consultations"
            value={consultations.length}
            subtitle="Demo records"
            icon={ClipboardList}
            accent="blue"
          />
          <StatCard
            title="Notes Pending Approval"
            value={pendingNotesCount}
            subtitle="Draft SOAP notes"
            icon={FileClock}
            accent="amber"
          />
          <StatCard
            title="Prescriptions Created"
            value={prescriptions.length}
            subtitle="Draft & approved samples"
            icon={Pill}
            accent="emerald"
          />
        </section>

        {/* Recent Consultations + Recent Activity */}
        <section className="grid grid-cols-1 gap-6 xl:grid-cols-3">
          <div className="xl:col-span-2 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-slate-900">
                Recent Consultations
              </h3>
              <Button variant="ghost" size="sm" onClick={() => navigate('/consultations')}>
                View all
              </Button>
            </div>
            <DataTable
              columns={columns}
              data={consultations.slice(0, 5)}
              emptyTitle="No consultations yet"
              emptyDescription="Create a demonstration consultation to see it listed here."
            />
          </div>

          <div className="space-y-3">
            <h3 className="text-base font-semibold text-slate-900">Recent Activity</h3>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <ul className="divide-y divide-slate-100">
                {recentActivities.map((item) => {
                  const meta = activityIcons[item.type] || activityIcons.note
                  const Icon = meta.icon
                  return (
                    <li key={item.id} className="flex items-start gap-3 py-3 first:pt-0 last:pb-0">
                      <div
                        className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${meta.color}`}
                      >
                        <Icon className="h-4 w-4" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-medium text-slate-900">{item.title}</p>
                        <p className="mt-0.5 text-xs text-slate-500">{item.description}</p>
                        <p className="mt-1 text-[11px] text-slate-400">{item.time}</p>
                      </div>
                    </li>
                  )
                })}
              </ul>
            </div>
          </div>
        </section>
      </div>

      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title="New Consultation"
        subtitle="Create a demonstration consultation entry in temporary browser state."
      >
        <ConsultationForm
          patients={patients}
          onSubmit={handleCreateConsultation}
          onCancel={() => setIsModalOpen(false)}
        />
      </Modal>
    </DashboardLayout>
  )
}

export default Dashboard
