import { Clock, Trash2 } from 'lucide-react'
import type { Job, JobStatus } from '../lib/types'

interface Props {
  jobs: Job[]
  selectedId: string | null
  onSelect: (jobId: string) => void
  onDelete: (jobId: string) => void
}

const STATUS_DOT: Record<JobStatus, string> = {
  queued: 'bg-slate-400',
  running: 'bg-indigo-400 animate-pulse',
  completed: 'bg-emerald-400',
  failed: 'bg-rose-400',
}

export function JobHistory({ jobs, selectedId, onSelect, onDelete }: Props) {
  return (
    <div className="card p-4">
      <div className="mb-3 flex items-center gap-2">
        <Clock className="h-4 w-4 text-indigo-400" />
        <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-300">
          History ({jobs.length})
        </h3>
      </div>

      {jobs.length === 0 ? (
        <p className="text-xs text-slate-500">No generated blogs yet.</p>
      ) : (
        <ul className="max-h-[420px] space-y-1.5 overflow-y-auto pr-1">
          {jobs.map((job) => {
            const active = job.id === selectedId
            const title = job.plan?.blog_title || job.topic
            return (
              <li
                key={job.id}
                className={`group flex items-start justify-between gap-2 rounded-lg border px-3 py-2.5 transition ${
                  active
                    ? 'border-indigo-500/60 bg-indigo-500/10'
                    : 'border-slate-800/80 bg-slate-950/40 hover:border-slate-700'
                }`}
              >
                <button
                  type="button"
                  onClick={() => onSelect(job.id)}
                  className="min-w-0 flex-1 text-left"
                >
                  <div className="flex items-center gap-2">
                    <span className={`h-2 w-2 shrink-0 rounded-full ${STATUS_DOT[job.status]}`} />
                    <span className="truncate text-xs font-medium text-slate-100">{title}</span>
                  </div>
                  <div className="mt-1 flex items-center gap-2 text-[11px] text-slate-500">
                    <span>{job.status}</span>
                    {job.mode && <span>· {job.mode}</span>}
                    <span>· {new Date(job.created_at).toLocaleDateString()}</span>
                  </div>
                </button>
                <button
                  type="button"
                  onClick={() => onDelete(job.id)}
                  title="Delete job"
                  className="rounded p-1 text-slate-500 opacity-0 transition hover:bg-rose-500/15 hover:text-rose-300 group-hover:opacity-100"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
