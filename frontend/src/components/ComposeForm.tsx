import { useState } from 'react'
import { Sparkles, Loader2 } from 'lucide-react'
import type { CreateJobInput } from '../lib/api'

interface Props {
  onSubmit: (input: CreateJobInput) => void
  busy: boolean
}

const EXAMPLES = [
  'Self-attention in Transformer architecture',
  'LangGraph fan-out/fan-in patterns for production',
  'This week in AI infrastructure and model releases',
  'PostgreSQL connection pooling with PgBouncer',
]

export function ComposeForm({ onSubmit, busy }: Props) {
  const [topic, setTopic] = useState('')
  const [asOf, setAsOf] = useState('')
  const [recencyDays, setRecencyDays] = useState(7)

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    if (topic.trim().length < 3 || busy) return
    onSubmit({
      topic: topic.trim(),
      as_of: asOf || null,
      recency_days: recencyDays,
    })
  }

  return (
    <form onSubmit={submit} className="card p-5">
      <div className="mb-4 flex items-center gap-2">
        <Sparkles className="h-5 w-5 text-indigo-400" />
        <h2 className="text-lg font-semibold text-white">Compose a technical blog</h2>
      </div>

      <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-slate-400">
        Topic
      </label>
      <textarea
        className="input min-h-[92px] resize-y"
        placeholder="e.g. Understanding KV caching for LLM inference..."
        value={topic}
        onChange={(e) => setTopic(e.target.value)}
        maxLength={1000}
        required
      />

      <div className="mt-4 grid grid-cols-2 gap-3">
        <div>
          <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-slate-400">
            As of date <span className="normal-case text-slate-500">(optional)</span>
          </label>
          <input
            type="date"
            className="input"
            value={asOf}
            onChange={(e) => setAsOf(e.target.value)}
          />
        </div>
        <div>
          <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-slate-400">
            Recency window (days)
          </label>
          <input
            type="number"
            min={1}
            max={365}
            className="input"
            value={recencyDays}
            onChange={(e) => setRecencyDays(Number(e.target.value))}
          />
        </div>
      </div>

      <div className="mt-4">
        <p className="mb-2 text-xs text-slate-500">Try an example</p>
        <div className="flex flex-wrap gap-2">
          {EXAMPLES.map((example) => (
            <button
              key={example}
              type="button"
              onClick={() => setTopic(example)}
              className="rounded-full border border-slate-700 bg-slate-800/60 px-3 py-1 text-xs text-slate-300 hover:border-indigo-500/60 hover:text-indigo-200"
            >
              {example}
            </button>
          ))}
        </div>
      </div>

      <button type="submit" disabled={busy || topic.trim().length < 3} className="btn-primary mt-5 w-full">
        {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
        {busy ? 'Starting agent...' : 'Generate blog'}
      </button>
    </form>
  )
}
