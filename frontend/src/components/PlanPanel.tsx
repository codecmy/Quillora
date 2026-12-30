import { Code2, FileText, Link2, ListChecks, Search } from 'lucide-react'
import type { Plan } from '../lib/types'

interface Props {
  plan: Plan | null
}

export function PlanPanel({ plan }: Props) {
  if (!plan) {
    return (
      <div className="card p-5">
        <div className="flex items-center gap-2">
          <ListChecks className="h-4 w-4 text-indigo-400" />
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-300">
            Orchestrator Plan
          </h3>
        </div>
        <p className="mt-2 text-xs text-slate-500">
          Section outline will appear here once the orchestrator completes.
        </p>
      </div>
    )
  }

  return (
    <div className="card p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ListChecks className="h-4 w-4 text-indigo-400" />
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-300">
            Orchestrator Plan ({plan.tasks.length} sections)
          </h3>
        </div>
        <span className="rounded-full border border-slate-700 bg-slate-800 px-2.5 py-0.5 text-xs text-slate-300">
          {plan.blog_kind}
        </span>
      </div>

      <div className="mb-4 space-y-1 text-xs text-slate-400">
        <p className="text-sm font-medium text-white">{plan.blog_title}</p>
        <p>
          <span className="text-slate-500">Audience:</span> {plan.audience} ·{' '}
          <span className="text-slate-500">Tone:</span> {plan.tone}
        </p>
      </div>

      <ol className="space-y-3">
        {plan.tasks.map((task) => (
          <li
            key={task.id}
            className="rounded-lg border border-slate-800 bg-slate-950/50 p-3.5"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="inline-flex h-5 w-5 items-center justify-center rounded bg-indigo-500/20 font-mono text-[11px] font-semibold text-indigo-300">
                  {task.id}
                </span>
                <span className="text-sm font-medium text-slate-100">{task.title}</span>
              </div>
              <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                <span className="inline-flex items-center gap-1 rounded bg-slate-800 px-2 py-0.5 text-slate-300">
                  <FileText className="h-3 w-3" />~{task.target_words}w
                </span>
                {task.requires_code && (
                  <span className="inline-flex items-center gap-1 rounded bg-amber-500/15 px-2 py-0.5 text-amber-300">
                    <Code2 className="h-3 w-3" />code
                  </span>
                )}
                {task.requires_citations && (
                  <span className="inline-flex items-center gap-1 rounded bg-sky-500/15 px-2 py-0.5 text-sky-300">
                    <Link2 className="h-3 w-3" />citations
                  </span>
                )}
                {task.requires_research && (
                  <span className="inline-flex items-center gap-1 rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-300">
                    <Search className="h-3 w-3" />research
                  </span>
                )}
              </div>
            </div>
            <p className="mt-1.5 text-xs text-slate-400">{task.goal}</p>
            <ul className="mt-2 list-disc space-y-0.5 pl-5 text-xs text-slate-400">
              {task.bullets.map((bullet, idx) => (
                <li key={idx}>{bullet}</li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </div>
  )
}
