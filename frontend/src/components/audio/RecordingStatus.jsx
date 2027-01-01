import { Circle, CirclePause, CircleCheck, CircleAlert } from 'lucide-react'

const statusStyles = {
  idle: 'bg-slate-100 text-slate-600',
  recording: 'bg-rose-50 text-rose-700',
  paused: 'bg-amber-50 text-amber-700',
  ready: 'bg-emerald-50 text-emerald-700',
  error: 'bg-rose-50 text-rose-700',
}

function RecordingStatus({ status }) {
  const Icon =
    status === 'recording'
      ? Circle
      : status === 'paused'
        ? CirclePause
        : status === 'ready'
          ? CircleCheck
          : status === 'error'
            ? CircleAlert
            : Circle
  const label = {
    idle: 'Ready to record',
    recording: 'Recording',
    paused: 'Recording paused',
    ready: 'Preview ready',
    error: 'Recording unavailable',
  }[status]

  return (
    <span className={`inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-semibold ${statusStyles[status]}`}>
      <Icon className={`h-3.5 w-3.5 ${status === 'recording' ? 'animate-pulse' : ''}`} />
      {label}
    </span>
  )
}

export default RecordingStatus
