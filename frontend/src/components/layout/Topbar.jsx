import { Menu, Search, Bell } from 'lucide-react'
import { currentDoctor } from '../../data/mockData'

function Topbar({ title, onMenuClick }) {
  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-4 border-b border-slate-200 bg-white/95 px-4 backdrop-blur-xs sm:px-6">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onMenuClick}
          aria-label="Open menu"
          className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden cursor-pointer"
        >
          <Menu className="h-5 w-5" />
        </button>
        <h1 className="truncate text-lg font-semibold text-slate-900 sm:text-xl">{title}</h1>
      </div>

      <div className="flex items-center gap-3 sm:gap-4">
        {/* Visual-only global search */}
        <div className="relative hidden md:block">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="search"
            placeholder="Quick search (visual preview)..."
            aria-label="Quick search (visual only)"
            readOnly
            className="w-60 rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-9 pr-3 text-sm text-slate-500 placeholder:text-slate-400 focus:outline-none cursor-default"
            title="Global search is a visual placeholder in Step 3. Use table search inside Patients or Consultations."
          />
        </div>

        {/* Visual-only notification icon */}
        <button
          type="button"
          aria-label="Notifications (visual placeholder)"
          title="Notifications are a visual placeholder in Step 3"
          className="relative rounded-lg p-2 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-700 cursor-pointer"
        >
          <Bell className="h-5 w-5" />
          <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-teal-500 ring-2 ring-white" />
        </button>

        {/* Doctor profile */}
        <div className="flex items-center gap-2.5 border-l border-slate-200 pl-3 sm:pl-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-blue-600 text-xs font-semibold text-white">
            {currentDoctor.initials}
          </div>
          <div className="hidden text-left sm:block leading-tight">
            <p className="text-sm font-medium text-slate-900">{currentDoctor.fullName}</p>
            <p className="text-xs text-slate-500">{currentDoctor.specialty}</p>
          </div>
        </div>
      </div>
    </header>
  )
}

export default Topbar
