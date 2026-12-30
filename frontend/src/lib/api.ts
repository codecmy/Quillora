import type { Blog, Job } from './types'

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

async function request<T>(
  path: string,
  getToken: () => Promise<string | null>,
  init: RequestInit = {},
): Promise<T> {
  const token = await getToken()
  const headers = new Headers(init.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers })
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') detail = body.detail
    } catch {
      // non-JSON error body
    }
    throw new ApiError(detail, res.status)
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export interface CreateJobInput {
  topic: string
  as_of?: string | null
  recency_days?: number
}

export const api = {
  createJob: (getToken: () => Promise<string | null>, body: CreateJobInput) =>
    request<Job>('/jobs', getToken, { method: 'POST', body: JSON.stringify(body) }),

  listJobs: (getToken: () => Promise<string | null>) => request<Job[]>('/jobs', getToken),

  getJob: (getToken: () => Promise<string | null>, jobId: string) =>
    request<Job>(`/jobs/${encodeURIComponent(jobId)}`, getToken),

  deleteJob: (getToken: () => Promise<string | null>, jobId: string) =>
    request<void>(`/jobs/${encodeURIComponent(jobId)}`, getToken, { method: 'DELETE' }),

  getBlog: (getToken: () => Promise<string | null>, jobId: string) =>
    request<Blog>(`/blogs/${encodeURIComponent(jobId)}`, getToken),

  downloadUrl: (jobId: string) => `${API_BASE}/blogs/${encodeURIComponent(jobId)}/download`,

  downloadBlog: async (getToken: () => Promise<string | null>, jobId: string, filename: string) => {
    const token = await getToken()
    const headers = new Headers()
    if (token) headers.set('Authorization', `Bearer ${token}`)
    const res = await fetch(`${API_BASE}/blogs/${encodeURIComponent(jobId)}/download`, { headers })
    if (!res.ok) throw new ApiError(`Download failed (${res.status})`, res.status)
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  },

  health: (getToken: () => Promise<string | null>) => request<unknown>('/health', getToken),
}
