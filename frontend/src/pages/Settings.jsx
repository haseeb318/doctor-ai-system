import { User, ShieldCheck, Sliders } from 'lucide-react'
import DashboardLayout from '../components/layout/DashboardLayout'
import Input from '../components/common/Input'
import { currentDoctor } from '../data/mockData'

function Settings() {
  return (
    <DashboardLayout title="Settings">
      <div className="space-y-6">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Settings</h2>
            <p className="mt-1 text-sm text-slate-500">
              Visual preview of doctor profile, account information, and application preferences.
            </p>
          </div>
          <span className="inline-flex w-fit items-center rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700">
            Visual Placeholder — Read Only
          </span>
        </div>

        {/* Doctor Profile */}
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-5 flex items-center gap-3 border-b border-slate-100 pb-4">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-50 text-teal-600">
              <User className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-slate-900">Doctor Profile</h3>
              <p className="text-xs text-slate-500">
                Clinical display details shown across notes and prescriptions.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input label="Full Name" name="fullName" value={currentDoctor.fullName} disabled />
            <Input label="Specialty" name="specialty" value={currentDoctor.specialty} disabled />
            <Input label="Department" name="department" value={currentDoctor.department} disabled />
            <Input label="License ID (Demo)" name="license" value={currentDoctor.licenseNumber} disabled />
          </div>
        </section>

        {/* Account Information */}
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-5 flex items-center gap-3 border-b border-slate-100 pb-4">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-slate-900">Account Information</h3>
              <p className="text-xs text-slate-500">
                Authentication and password management will be enabled in a later step.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input label="Email Address" name="email" value={currentDoctor.email} disabled />
            <Input label="Phone Number" name="phone" value={currentDoctor.phone} disabled />
            <Input label="Account Role" name="role" value="Doctor" disabled />
            <Input label="Password Status" name="passwordStatus" value="Managed in backend (Step 4+)" disabled />
          </div>
        </section>

        {/* Application Preferences */}
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-5 flex items-center gap-3 border-b border-slate-100 pb-4">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
              <Sliders className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-slate-900">Application Preferences</h3>
              <p className="text-xs text-slate-500">
                Preview toggles for future clinical documentation workflow settings.
              </p>
            </div>
          </div>

          <div className="divide-y divide-slate-100 text-sm">
            {[
              {
                title: 'Require manual review before approving SOAP notes',
                description: 'Always keep AI-generated notes in Draft status until signed by a doctor.',
                enabled: true,
              },
              {
                title: 'Display allergy alerts on consultation intake',
                description: 'Highlight recorded patient allergies prominently during prescribing.',
                enabled: true,
              },
              {
                title: 'Compact table density',
                description: 'Show more records per screen on large desktop displays.',
                enabled: false,
              },
            ].map((pref) => (
              <div key={pref.title} className="flex items-center justify-between gap-4 py-3.5 first:pt-0 last:pb-0">
                <div>
                  <p className="font-medium text-slate-900">{pref.title}</p>
                  <p className="text-xs text-slate-500">{pref.description}</p>
                </div>
                <span
                  className={`inline-flex shrink-0 items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
                    pref.enabled
                      ? 'bg-teal-50 text-teal-700 border border-teal-200'
                      : 'bg-slate-100 text-slate-600 border border-slate-200'
                  }`}
                >
                  {pref.enabled ? 'On (Preview)' : 'Off (Preview)'}
                </span>
              </div>
            ))}
          </div>
        </section>
      </div>
    </DashboardLayout>
  )
}

export default Settings
