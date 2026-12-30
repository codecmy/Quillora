import { CheckCircle2, Circle, Loader2, SkipForward, XCircle } from 'lucide-react'
import { PIPELINE_NODES, deriveNodeStatuses, type NodeStatus } from '../lib/pipeline'
import type { Job, JobEvent } from '../lib/types'

interface Props {
  job: Job | null
  events: JobEvent[]
}

function StatusIcon({ status }: { status: NodeStatus }) {
  switch (status) {
    case 'running':
      return <Loader2 className="h-4 w-4 animate-spin text-indigo-400" />
    case 'done':
      return <CheckCircle2 className="h-4 w-4 text-emerald-400" />
    case 'error':
      return <XCircle className="h-4 w-4 text-rose-400" />
    case 'skipped':
      return <SkipForward className="h-4 w-4 text-slate-500" />
    default:
      return <Circle className="h-4 w-4 text-slate-600" />
  }
}

const BADGE_CLASS: Record<NodeStatus, string> = {
  pending: 'border-slate-800 bg-slate-900/40 text-slate-400',
  running: 'border-indigo-500/70 bg-indigo-500/10 text-indigo-100',
  done: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-100',
  error: 'border-rose-500/50 bg-rose-500/10 text-rose-100',
  skipped: 'border-slate-800 bg-slate-900/20 text-slate-500',
}

export function PipelineTracker({ job, events }: Props) {
  const statuses = deriveNodeStatuses(events, job?.status ?? null)
  const workerDone = events.filter((e) => e.node === 'worker' && e.status === 'done').length
  const totalTasks = job?.plan?.tasks.length ?? (events.find((e) => e.node === 'fanout')?.payload?.task_count as number | undefined) ?? 0
  const latestMessage = events.length > 0 ? events[events.length - 1].message : null

  const recentLogs = events.slice(-6).reverse()

  return (
    <div className="card p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-300">
            LangGraph Pipeline
          </h3>
          <p className="mt-0.5 text-xs text-slate-500">
            router → research? → orchestrator → fanout → workers → reducer
          </p>
        </div>
        {job?.mode && (
          <span className="rounded-full border border-indigo-500/40 bg-indigo-500/10 px-2.5 py-0.5 text-xs font-medium text-indigo-300">
            mode: {job.mode}
          </span>
        )}
      </div>

      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
        {PIPELINE_NODES.map((node) => {
          const st = statuses[node.id]
          const isWorker = node.id === 'worker' && totalTasks > 0
          return (
            <div
              key={node.id}
              className={`rounded-lg border p-3 transition ${BADGE_CLASS[st]}`}
            >
              <div className="flex items-center justify-between gap-1.5">
                <span className="text-xs font-semibold">{node.label}</span>
                <StatusIcon status={st} />
              </div>
              <p className="mt-1 text-[11px] leading-tight opacity-75">
                {isWorker ? `${workerDone}/${totalTasks} sections` : node.subtitle}
              </p>
            </div>
          )
        })}
      </div>

      {latestMessage && (
        <p className="mt-3 text-xs text-slate-400">
          <span className="font-medium text-slate-300">Latest:</span> {latestMessage}
        </p>
      )}

      {job?.error && (
        <div className="mt-3 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
          {job.error}
        </div>
      )}

      {recentLogs.length > 0 && (
        <div className="mt-4 border-t border-slate-800 pt-3">
          <p className="mb-2 text-[11px] font-medium uppercase tracking-wide text-slate-500">
            Event log
          </p>
          <ul className="space-y-1 text-xs">
            {recentLogs.map((ev) => (
              <li key={ev.id} className="flex items-baseline gap-2 text-slate-400">
                <span className="w-20 shrink-0 font-mono text-[11px] text-indigo-300">
                  {ev.node}
                </span>
                <span className="truncate">{ev.message}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
