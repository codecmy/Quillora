import type { ReactNode } from 'react'

export type JobStatus = 'queued' | 'running' | 'completed' | 'failed'

export interface Task {
  id: number
  title: string
  goal: string
  bullets: string[]
  target_words: number
  tags: string[]
  requires_research: boolean
  requires_citations: boolean
  requires_code: boolean
}

export interface Plan {
  blog_title: string
  audience: string
  tone: string
  blog_kind: string
  constraints: string[]
  tasks: Task[]
}

export interface EvidenceItem {
  title: string
  url: string
  published_at: string | null
  snippet: string | null
  source: string | null
}

export interface Job {
  id: string
  owner_user_id: string
  topic: string
  as_of: string
  recency_days: number
  status: JobStatus
  mode: string | null
  needs_research: boolean
  queries: string[]
  evidence: EvidenceItem[]
  plan: Plan | null
  sections: Array<[number, string]>
  merged_md: string | null
  error: string | null
  created_at: string
  started_at: string | null
  finished_at: string | null
}

export interface JobEvent {
  id: number
  job_id: string
  node: string
  status: string
  message: string
  payload: Record<string, unknown> | null
  created_at: string
}

export interface Blog {
  id: string
  job_id: string
  title: string
  markdown: string
  section_count: number
  word_count: number
  created_at: string
}

export interface AuthContextValue {
  getToken: () => Promise<string | null>
  userLabel: string
  authControls: ReactNode
  clerkEnabled: boolean
}
