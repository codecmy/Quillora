import { useState } from 'react'
import { Check, Copy, Download, FileCode2 } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import remarkMath from 'remark-math'
import rehypeKatex from 'rehype-katex'
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter'
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism'
import { api } from '../lib/api'

interface Props {
  jobId: string
  title: string
  markdown: string
  getToken: () => Promise<string | null>
}

export function ArticleView({ jobId, title, markdown, getToken }: Props) {
  const [copied, setCopied] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [showRaw, setShowRaw] = useState(false)

  const wordCount = markdown.trim() ? markdown.trim().split(/\s+/).length : 0

  const copyMarkdown = async () => {
    try {
      await navigator.clipboard.writeText(markdown)
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      // clipboard unavailable
    }
  }

  const download = async () => {
    setDownloading(true)
    try {
      const safe = title.replace(/[^a-zA-Z0-9_-]+/g, '-').slice(0, 80) || 'blog'
      await api.downloadBlog(getToken, jobId, `${safe}.md`)
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-slate-900/90 px-5 py-3">
        <div className="text-xs text-slate-400">
          <span className="font-semibold text-slate-200">{wordCount.toLocaleString()}</span> words
          <span className="mx-2 text-slate-600">·</span>
          <span>Markdown preview</span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowRaw((v) => !v)}
            className="btn-ghost px-3 py-1.5 text-xs"
          >
            <FileCode2 className="h-3.5 w-3.5" />
            {showRaw ? 'Preview' : 'Raw MD'}
          </button>
          <button
            type="button"
            onClick={copyMarkdown}
            className="btn-ghost px-3 py-1.5 text-xs"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? 'Copied' : 'Copy'}
          </button>
          <button
            type="button"
            onClick={download}
            disabled={downloading}
            className="btn-primary px-3 py-1.5 text-xs"
          >
            <Download className="h-3.5 w-3.5" />
            {downloading ? 'Saving...' : 'Download .md'}
          </button>
        </div>
      </div>

      {showRaw ? (
        <pre className="max-h-[75vh] overflow-auto bg-slate-950 p-5 font-mono text-xs leading-relaxed text-slate-300">
          {markdown}
        </pre>
      ) : (
        <article className="article-body px-6 py-7">
          <ReactMarkdown
            remarkPlugins={[remarkGfm, remarkMath]}
            rehypePlugins={[rehypeKatex]}
            components={{
              code({ className, children, ...props }) {
                const match = /language-(\w+)/.exec(className || '')
                const code = String(children).replace(/\n$/, '')
                if (match) {
                  return (
                    <SyntaxHighlighter
                      style={oneDark}
                      language={match[1]}
                      PreTag="div"
                      customStyle={{
                        margin: '1.25rem 0',
                        borderRadius: '0.75rem',
                        border: '1px solid rgb(30 41 59)',
                        fontSize: '13px',
                      }}
                    >
                      {code}
                    </SyntaxHighlighter>
                  )
                }
                return (
                  <code className={className} {...props}>
                    {children}
                  </code>
                )
              },
            }}
          >
            {markdown}
          </ReactMarkdown>
        </article>
      )}
    </div>
  )
}
