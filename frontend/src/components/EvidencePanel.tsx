import { ExternalLink, Globe, Search } from 'lucide-react'
import type { EvidenceItem } from '../lib/types'

interface Props {
  mode: string | null
  needsResearch: boolean
  queries: string[]
  evidence: EvidenceItem[]
}

export function EvidencePanel({ mode, needsResearch, queries, evidence }: Props) {
  return (
    <div className="card p-5">
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Globe className="h-4 w-4 text-indigo-400" />
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-300">
            Router & Evidence
          </h3>
        </div>
        {mode && (
          <span className="rounded-full border border-slate-700 bg-slate-800 px-2.5 py-0.5 text-xs text-slate-300">
            {needsResearch ? 'Research enabled' : 'Closed-book (no search)'}
          </span>
        )}
      </div>

      {queries.length > 0 && (
        <div className="mb-4">
          <p className="mb-2 flex items-center gap-1.5 text-xs font-medium text-slate-400">
            <Search className="h-3.5 w-3.5" />
            Search queries ({queries.length})
          </p>
          <div className="flex flex-wrap gap-1.5">
            {queries.map((q) => (
              <span
                key={q}
                className="rounded-md border border-slate-700/80 bg-slate-800/70 px-2 py-1 text-xs text-slate-300"
              >
                {q}
              </span>
            ))}
          </div>
        </div>
      )}

      {evidence.length === 0 ? (
        <p className="text-xs text-slate-500">
          {needsResearch
            ? 'No evidence items collected yet.'
            : 'No web search required for this topic.'}
        </p>
      ) : (
        <ul className="space-y-2.5">
          {evidence.map((item) => (
            <li
              key={item.url}
              className="rounded-lg border border-slate-800 bg-slate-950/50 p-3"
            >
              <div className="flex items-start justify-between gap-2">
                <a
                  href={item.url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-sm font-medium text-indigo-300 hover:text-indigo-200 hover:underline"
                >
                  {item.title || item.url}
                </a>
                <ExternalLink className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-500" />
              </div>
              {item.snippet && (
                <p className="mt-1 text-xs leading-relaxed text-slate-400">{item.snippet}</p>
              )}
              <div className="mt-1.5 flex flex-wrap gap-3 text-[11px] text-slate-500">
                {item.source && <span>{item.source}</span>}
                <span>{item.published_at || 'date unknown'}</span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
