import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertTriangle, BookOpen, FileText, Globe, ListChecks } from 'lucide-react'
import { ComposeForm } from './components/ComposeForm'
import { PipelineTracker } from './components/PipelineTracker'
import { EvidencePanel } from './components/EvidencePanel'
import { PlanPanel } from './components/PlanPanel'
import { ArticleView } from './components/ArticleView'
import { JobHistory } from './components/JobHistory'
import { api, type CreateJobInput } from './lib/api'
import { subscribeJobEvents } from './lib/events'
import type { AuthContextValue, Job, JobEvent } from './lib/types'

type Tab = 'article' | 'plan' | 'evidence'

interface Props {
  auth: AuthContextValue
}

export default function App({ auth }: Props) {
  const { getToken, authControls, clerkEnabled, userLabel } = auth
  const [jobs, setJobs] = useState<Job[]>([])
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null)
  const [activeJob, setActiveJob] = useState<Job | null>(null)
  const [events, setEvents] = useState<JobEvent[]>([])
  const [tab, setTab] = useState<Tab>('article')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const unsubRef = useRef<(() => void) | null>(null)

  const stopStream = useCallback(() => {
    if (unsubRef.current) {
      unsubRef.current()
      unsubRef.current = null
    }
  }, [])

  const loadJobs = useCallback(async () => {
    try {
      const list = await api.listJobs(getToken)
      setJobs(list)
      setError(null)
    } catch (err) {
      setError((err as Error).message)
    }
  }, [getToken])

  const loadJobDetail = useCallback(
    async (jobId: string) => {
      try {
        const detail = await api.getJob(getToken, jobId)
        setActiveJob(detail)
        setJobs((prev) => {
          const exists = prev.some((j) => j.id === detail.id)
          return exists
            ? prev.map((j) => (j.id === detail.id ? detail : j))
            : [detail, ...prev]
        })
        return detail
      } catch (err) {
        setError((err as Error).message)
        return null
      }
    },
    [getToken],
  )

  const attachStream = useCallback(
    async (jobId: string) => {
      stopStream()
      const unsub = await subscribeJobEvents({
        jobId,
        after: 0,
        getToken,
        onEvent: (ev) => {
          setEvents((prev) => (prev.some((e) => e.id === ev.id) ? prev : [...prev, ev]))
        },
        onDone: () => {
          void loadJobDetail(jobId)
          void loadJobs()
        },
        onError: (msg) => {
          setError(msg)
        },
      })
      unsubRef.current = unsub
    },
    [getToken, loadJobDetail, loadJobs, stopStream],
  )

  const selectJob = useCallback(
    async (jobId: string) => {
      setSelectedJobId(jobId)
      setEvents([])
      setError(null)
      const detail = await loadJobDetail(jobId)
      if (!detail) return
      setTab(detail.merged_md ? 'article' : 'plan')
      await attachStream(jobId)
    },
    [attachStream, loadJobDetail],
  )

  const handleCreate = async (input: CreateJobInput) => {
    setBusy(true)
    setError(null)
    try {
      const created = await api.createJob(getToken, input)
      setJobs((prev) => [created, ...prev])
      setSelectedJobId(created.id)
      setActiveJob(created)
      setEvents([])
      setTab('article')
      await attachStream(created.id)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const handleDelete = async (jobId: string) => {
    try {
      await api.deleteJob(getToken, jobId)
      setJobs((prev) => prev.filter((j) => j.id !== jobId))
      if (selectedJobId === jobId) {
        stopStream()
        setSelectedJobId(null)
        setActiveJob(null)
        setEvents([])
      }
    } catch (err) {
      setError((err as Error).message)
    }
  }

  useEffect(() => {
    void loadJobs()
    return () => stopStream()
  }, [loadJobs, stopStream])

  // Switch to article automatically when markdown arrives on completion
  useEffect(() => {
    if (activeJob?.status === 'completed' && activeJob.merged_md) {
      setTab('article')
    }
  }, [activeJob?.status, activeJob?.merged_md])

  const routerEvent = events.find((e) => e.node === 'router' && e.status === 'done')
  const mode = activeJob?.mode || (routerEvent?.payload?.mode as string | undefined) || null
  const needsResearch =
    activeJob?.needs_research ?? Boolean(routerEvent?.payload?.needs_research)
  const queries =
    activeJob?.queries && activeJob.queries.length > 0
      ? activeJob.queries
      : ((routerEvent?.payload?.queries as string[] | undefined) ?? [])

  const researchEvent = events.find((e) => e.node === 'research' && e.status === 'done')
  const evidence =
    activeJob?.evidence && activeJob.evidence.length > 0
      ? activeJob.evidence
      : ((researchEvent?.payload?.evidence as Job['evidence'] | undefined) ?? [])

  const orchEvent = events.find((e) => e.node === 'orchestrator' && e.status === 'done')
  const plan =
    activeJob?.plan ?? ((orchEvent?.payload?.plan as Job['plan'] | undefined) ?? null)

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="sticky top-0 z-10 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600/20 text-indigo-400">
              <BookOpen className="h-4 w-4" />
            </div>
            <div>
              <h1 className="text-sm font-semibold text-white">Blog Writing Agent</h1>
              <p className="text-[11px] text-slate-500">
                LangGraph · Groq · Tavily · PostgreSQL
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span className="hidden text-xs text-slate-400 sm:inline">{userLabel}</span>
            {authControls}
          </div>
        </div>
      </header>

      {!clerkEnabled && (
        <div className="border-b border-amber-500/30 bg-amber-500/10">
          <div className="mx-auto flex max-w-7xl items-center gap-2 px-4 py-2 text-xs text-amber-200 sm:px-6">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
            <span>
              Dev auth mode active: <code>VITE_CLERK_PUBLISHABLE_KEY</code> is a placeholder. Set
              real Clerk keys in <code>.env</code> to enable authentication.
            </span>
          </div>
        </div>
      )}

      <main className="mx-auto grid max-w-7xl grid-cols-1 gap-6 px-4 py-6 sm:px-6 lg:grid-cols-12">
        <aside className="space-y-5 lg:col-span-4">
          <ComposeForm onSubmit={handleCreate} busy={busy} />
          <JobHistory
            jobs={jobs}
            selectedId={selectedJobId}
            onSelect={selectJob}
            onDelete={handleDelete}
          />
        </aside>

        <section className="space-y-5 lg:col-span-8">
          {error && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
              {error}
            </div>
          )}

          {!activeJob ? (
            <div className="card flex flex-col items-center justify-center px-6 py-20 text-center">
              <BookOpen className="h-10 w-10 text-slate-600" />
              <h2 className="mt-4 text-base font-semibold text-slate-200">
                Ready to write a technical blog post
              </h2>
              <p className="mt-1.5 max-w-md text-xs text-slate-400">
                Enter a topic on the left to run the exact LangGraph workflow: Router → optional
                Tavily Research → Orchestrator Plan → Parallel Section Workers → Reducer.
              </p>
            </div>
          ) : (
            <>
              <PipelineTracker job={activeJob} events={events} />

              <div className="flex items-center gap-2 border-b border-slate-800">
                <button
                  type="button"
                  onClick={() => setTab('article')}
                  className={`inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-medium transition ${
                    tab === 'article'
                      ? 'border-indigo-500 text-white'
                      : 'border-transparent text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <FileText className="h-3.5 w-3.5" />
                  Article
                </button>
                <button
                  type="button"
                  onClick={() => setTab('plan')}
                  className={`inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-medium transition ${
                    tab === 'plan'
                      ? 'border-indigo-500 text-white'
                      : 'border-transparent text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <ListChecks className="h-3.5 w-3.5" />
                  Plan {plan ? `(${plan.tasks.length})` : ''}
                </button>
                <button
                  type="button"
                  onClick={() => setTab('evidence')}
                  className={`inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-medium transition ${
                    tab === 'evidence'
                      ? 'border-indigo-500 text-white'
                      : 'border-transparent text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <Globe className="h-3.5 w-3.5" />
                  Evidence ({evidence.length})
                </button>
              </div>

              {tab === 'article' &&
                (activeJob.merged_md ? (
                  <ArticleView
                    jobId={activeJob.id}
                    title={plan?.blog_title || activeJob.topic}
                    markdown={activeJob.merged_md}
                    getToken={getToken}
                  />
                ) : (
                  <div className="card p-8 text-center text-xs text-slate-400">
                    {activeJob.status === 'failed'
                      ? 'Job failed before producing an article. Inspect the error above.'
                      : 'Generating sections with parallel workers… the finished article will appear here.'}
                  </div>
                ))}

              {tab === 'plan' && <PlanPanel plan={plan} />}

              {tab === 'evidence' && (
                <EvidencePanel
                  mode={mode}
                  needsResearch={needsResearch}
                  queries={queries}
                  evidence={evidence}
                />
              )}
            </>
          )}
        </section>
      </main>
    </div>
  )
}
