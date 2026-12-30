import { API_BASE } from './api'
import type { JobEvent } from './types'

interface SubscribeOptions {
  jobId: string
  after?: number
  getToken: () => Promise<string | null>
  onEvent: (event: JobEvent) => void
  onDone: (status: string) => void
  onError: (message: string) => void
}

/**
 * Fetch-based SSE reader. Unlike EventSource it can send the Clerk Bearer token.
 */
export async function subscribeJobEvents({
  jobId,
  after = 0,
  getToken,
  onEvent,
  onDone,
  onError,
}: SubscribeOptions): Promise<() => void> {
  const controller = new AbortController()
  const token = await getToken()

  ;(async () => {
    try {
      const headers = new Headers({ Accept: 'text/event-stream' })
      if (token) headers.set('Authorization', `Bearer ${token}`)
      const res = await fetch(
        `${API_BASE}/jobs/${encodeURIComponent(jobId)}/events?after=${after}`,
        { headers, signal: controller.signal },
      )
      if (!res.ok || !res.body) {
        onError(`Event stream failed (${res.status})`)
        return
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })

        let boundary = buffer.indexOf('\n\n')
        while (boundary !== -1) {
          const frame = buffer.slice(0, boundary)
          buffer = buffer.slice(boundary + 2)
          boundary = buffer.indexOf('\n\n')

          const lines = frame.split('\n')
          let eventName = 'message'
          const dataLines: string[] = []
          for (const line of lines) {
            if (line.startsWith('event: ')) eventName = line.slice(7).trim()
            else if (line.startsWith('data: ')) dataLines.push(line.slice(6))
          }
          if (dataLines.length === 0) continue
          const raw = dataLines.join('\n')
          try {
            const parsed = JSON.parse(raw)
            if (eventName === 'node') onEvent(parsed as JobEvent)
            else if (eventName === 'done') onDone(parsed.status)
            else if (eventName === 'error') onError(parsed.detail || 'Event stream error')
          } catch {
            // ignore keepalive or malformed frames
          }
        }
      }
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        onError((err as Error).message || 'Event stream disconnected')
      }
    }
  })()

  return () => controller.abort()
}
