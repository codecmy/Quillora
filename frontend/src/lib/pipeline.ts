import type { JobEvent } from './types'

export interface PipelineNode {
  id: string
  label: string
  subtitle: string
  optional?: boolean
}

/** Exact node sequence from 5_bwa_image.ipynb (image stages deferred). */
export const PIPELINE_NODES: PipelineNode[] = [
  { id: 'router', label: 'Router', subtitle: 'mode + 3–10 queries' },
  { id: 'research', label: 'Research', subtitle: 'Tavily → EvidencePack', optional: true },
  { id: 'orchestrator', label: 'Orchestrator', subtitle: 'Plan (5–9 tasks)' },
  { id: 'fanout', label: 'Fanout', subtitle: 'Send("worker") per task' },
  { id: 'worker', label: 'Workers', subtitle: 'Markdown sections (parallel)' },
  { id: 'reducer', label: 'Reducer', subtitle: 'merge_content → final' },
]

export type NodeStatus = 'pending' | 'running' | 'done' | 'error' | 'skipped'

export function deriveNodeStatuses(
  events: JobEvent[],
  jobStatus: string | null,
): Record<string, NodeStatus> {
  const statuses: Record<string, NodeStatus> = {}
  for (const node of PIPELINE_NODES) statuses[node.id] = 'pending'

  const routerResult = events.find((e) => e.node === 'router' && e.status === 'done')
  if (routerResult && routerResult.payload?.needs_research === false) {
    statuses.research = 'skipped'
  }

  for (const ev of events) {
    if (!(ev.node in statuses)) continue
    if (ev.status === 'running') statuses[ev.node] = 'running'
    else if (ev.status === 'done') statuses[ev.node] = 'done'
    else if (ev.status === 'error' || ev.status === 'failed') statuses[ev.node] = 'error'
  }

  if (jobStatus === 'failed') {
    for (const [key, value] of Object.entries(statuses)) {
      if (value === 'running' || value === 'pending') statuses[key] = 'error'
    }
  }
  return statuses
}
