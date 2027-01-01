import {
  Children,
  cloneElement,
  isValidElement,
  memo,
  useCallback,
  useMemo,
  useState,
} from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import remarkMath from 'remark-math'
import rehypeKatex from 'rehype-katex'
import {
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  FileText,
  Loader2,
} from 'lucide-react'
import { useUiStore } from '../stores/useUiStore.js'
import CodeBlock from './CodeBlock.jsx'

const CITE_PATTERN =
  /(\[(?:Kaynak|Source)\s+\d+(?:\s*,\s*(?:(?:Kaynak|Source)\s+)?\d+)*\])/gi

const EMPTY_SOURCES = []

function renderTextWithCitations(text, keyPrefix, activeCite, onCiteClick) {
  const parts = text.split(CITE_PATTERN)
  if (parts.length === 1) return text

  return parts.map((part, i) => {
    const key = `${keyPrefix}-${i}`

    if (/^\[(?:Kaynak|Source)\s+/i.test(part)) {
      const nums = part.match(/\d+/g) || []
      return (
        <span
          key={key}
          className="inline-flex items-center gap-0.5 ml-1 align-super"
        >
          {nums.map((n) => {
            const num = Number(n)
            const isActive = activeCite === num

            return (
              <button
                key={`${key}-c${num}`}
                type="button"
                onClick={() => onCiteClick(num)}
                title={`Kaynak ${num}`}
                className={`inline-flex items-center justify-center px-1.5 min-w-4.5 h-4.5 rounded text-[10px] font-mono font-medium transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 ${
                  isActive
                    ? 'bg-accent text-on-accent'
                    : 'bg-accent-soft text-accent-ink hover:bg-accent/20'
                }`}
              >
                {num}
              </button>
            )
          })}
        </span>
      )
    }

    return part
  })
}

function injectCitations(children, activeCite, onCiteClick, prefix = 'c') {
  return Children.map(children, (child, idx) => {
    if (typeof child === 'string') {
      return renderTextWithCitations(
        child,
        `${prefix}-${idx}`,
        activeCite,
        onCiteClick
      )
    }
    if (isValidElement(child)) {
      if (
        child.type === 'code' ||
        child.type === 'pre' ||
        child.type === CodeBlock
      ) {
        return child
      }
      if (child.props?.children) {
        return cloneElement(child, {
          children: injectCitations(
            child.props.children,
            activeCite,
            onCiteClick,
            `${prefix}-${idx}`
          ),
        })
      }
    }
    return child
  })
}

const AssistantMessage = memo(function AssistantMessage({
  message,
  isStreaming = false,
}) {
  const [expanded, setExpanded] = useState(false)
  const [copiedAnswer, setCopiedAnswer] = useState(false)
  const sources = message.sources || EMPTY_SOURCES

  // Yalnızca bu mesaja ait aktif atıf numarasını dinle (diğer mesajlar re-render olmaz)
  const activeCite = useUiStore((s) =>
    s.activeSourceKey?.msgId === message.id ? s.activeSourceKey.citeIndex : null
  )
  const openSource = useUiStore((s) => s.openSource)

  const handleCiteClick = useCallback(
    (citeNum) => {
      const hit = sources[citeNum - 1]
      if (!hit) return
      setExpanded(true)
      openSource(message.id, citeNum, hit.document_id)
    },
    [message.id, openSource, sources]
  )

  const handleCopyAnswer = async () => {
    try {
      await navigator.clipboard.writeText(message.answer || '')
      setCopiedAnswer(true)
      setTimeout(() => setCopiedAnswer(false), 1800)
    } catch {
      // Clipboard izni yoksa sessizce geç
    }
  }

  const components = useMemo(
    () => ({
      h1: ({ children }) => (
        <h1 className="font-display text-xl font-normal text-ink mt-4 mb-2 leading-snug">
          {injectCitations(children, activeCite, handleCiteClick, 'h1')}
        </h1>
      ),
      h2: ({ children }) => (
        <h2 className="font-display text-[17.5px] font-normal text-ink mt-4 mb-1.5 leading-snug">
          {injectCitations(children, activeCite, handleCiteClick, 'h2')}
        </h2>
      ),
      h3: ({ children }) => (
        <h3 className="text-[15px] font-semibold text-ink mt-3.5 mb-1 leading-snug">
          {injectCitations(children, activeCite, handleCiteClick, 'h3')}
        </h3>
      ),
      p: ({ children }) => (
        <p className="leading-[1.76]">
          {injectCitations(children, activeCite, handleCiteClick, 'p')}
        </p>
      ),
      ul: ({ children }) => (
        <ul className="space-y-1.5 pl-5 list-disc marker:text-accent/60">
          {children}
        </ul>
      ),
      ol: ({ children, start }) => (
        <ol
          start={start}
          className="space-y-1.5 pl-5 list-decimal marker:text-accent/70 marker:font-mono marker:text-[12.5px]"
        >
          {children}
        </ol>
      ),
      li: ({ children }) => (
        <li className="leading-[1.72]">
          {injectCitations(children, activeCite, handleCiteClick, 'li')}
        </li>
      ),
      blockquote: ({ children }) => (
        <blockquote className="border-l-2 border-accent/55 pl-4 py-0.5 text-ink-soft italic my-2">
          {injectCitations(children, activeCite, handleCiteClick, 'bq')}
        </blockquote>
      ),
      strong: ({ children }) => (
        <strong className="font-semibold text-ink">{children}</strong>
      ),
      a: ({ href, children }) => (
        <a
          href={href}
          target="_blank"
          rel="noreferrer"
          className="text-accent underline decoration-accent/40 underline-offset-2 hover:decoration-accent"
        >
          {children}
        </a>
      ),
      hr: () => <hr className="border-border my-4" />,
      table: ({ children }) => (
        <div className="my-3 overflow-x-auto rounded-xl border border-border bg-surface">
          <table className="w-full text-[13px] border-collapse text-left">
            {children}
          </table>
        </div>
      ),
      thead: ({ children }) => (
        <thead className="bg-sidebar/75 border-b border-border text-ink font-medium">
          {children}
        </thead>
      ),
      th: ({ children }) => (
        <th className="px-3.5 py-2 font-medium">
          {injectCitations(children, activeCite, handleCiteClick, 'th')}
        </th>
      ),
      td: ({ children }) => (
        <td className="px-3.5 py-2 border-t border-border/60 text-ink-soft">
          {injectCitations(children, activeCite, handleCiteClick, 'td')}
        </td>
      ),
      pre: ({ children }) => {
        const codeChild = Children.toArray(children).find((c) =>
          isValidElement(c)
        )
        if (codeChild) {
          const className = codeChild.props?.className || ''
          const langMatch = /language-([^\s]+)/.exec(className)
          const rawCode = String(codeChild.props?.children || '').replace(
            /\n$/,
            ''
          )
          return <CodeBlock language={langMatch?.[1] || ''} code={rawCode} />
        }
        return <CodeBlock language="" code={String(children || '')} />
      },
      code: ({ className, children }) => {
        const isBlock = Boolean(className && /language-/.test(className))
        if (isBlock) {
          return <code className={className}>{children}</code>
        }
        return (
          <code className="px-1.5 py-0.5 rounded-md bg-sidebar border border-border/80 text-[12.5px] font-mono text-ink">
            {children}
          </code>
        )
      },
    }),
    [activeCite, handleCiteClick]
  )

  const modeLabel = message.searchMode === 'vector' ? 'vektör' : 'hibrit'

  return (
    <article className="flex flex-col gap-3">
      {/* Kutusuz, doğrudan kağıt zemini üzerinde okuma alanı */}
      <div className="text-[14.5px] text-ink space-y-3">
        <ReactMarkdown
          remarkPlugins={[remarkGfm, remarkMath]}
          rehypePlugins={[rehypeKatex]}
          components={components}
        >
          {message.answer || ''}
        </ReactMarkdown>
        {isStreaming && (
          <span
            aria-hidden="true"
            className="inline-block w-1.5 h-4 align-middle bg-accent/70 animate-pulse rounded-xs"
          />
        )}
      </div>

      {/* Ayırt edici kaynak & meta alt çubuğu */}
      <div className="pt-2.5 mt-1 border-t border-border/70 flex flex-col gap-2.5">
        <div className="flex items-center justify-between gap-3">
          {sources.length > 0 ? (
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-[12px] font-medium transition-colors cursor-pointer focus:outline-none ${
                expanded
                  ? 'bg-accent-soft border-accent/35 text-accent-ink'
                  : 'bg-sidebar/70 border-border hover:bg-sidebar hover:border-border-hover text-accent-ink'
              }`}
            >
              <BookOpen className="size-3.5 opacity-80" />
              <span>{sources.length} kaynak</span>
              {expanded ? (
                <ChevronDown className="size-3.5 opacity-75" />
              ) : (
                <ChevronRight className="size-3.5 opacity-75" />
              )}
            </button>
          ) : isStreaming ? (
            <span className="inline-flex items-center gap-1.5 text-[12px] text-muted">
              <Loader2 className="size-3 animate-spin text-accent" />
              <span>Yanıt akıyor…</span>
            </span>
          ) : (
            <span className="text-[12px] text-muted">Kaynak eşleşmedi</span>
          )}

          <div className="flex items-center gap-2.5 min-w-0">
            {isStreaming ? (
              <span className="inline-flex items-center gap-1.5 text-[11px] font-mono text-muted truncate">
                <Loader2 className="size-3 animate-spin text-accent shrink-0" />
                <span>
                  {message.model ? `${message.model} · ` : ''}
                  {modeLabel}
                </span>
              </span>
            ) : (
              <>
                <span className="text-[11px] font-mono text-muted truncate">
                  {message.model} · {modeLabel}
                </span>

                <button
                  type="button"
                  onClick={handleCopyAnswer}
                  title="Yanıtı kopyala"
                  aria-label="Yanıtı kopyala"
                  className="p-1 rounded-md text-muted hover:text-ink hover:bg-sidebar transition-colors cursor-pointer shrink-0"
                >
                  {copiedAnswer ? (
                    <Check className="size-3.5 text-accent" />
                  ) : (
                    <Copy className="size-3.5" />
                  )}
                </button>
              </>
            )}
          </div>
        </div>

        {/* Birbirinden netçe ayrılmış kaynak kartları */}
        {expanded && sources.length > 0 && (
          <div className="grid grid-cols-1 gap-2 pt-0.5">
            {sources.map((src, idx) => {
              const citeNum = idx + 1
              const isActive = activeCite === citeNum
              const sectionLabel = src.section_path?.length
                ? src.section_path.join(' › ')
                : src.document_title
              const simPct = Math.round((src.similarity || 0) * 100)

              return (
                <button
                  key={src.id ?? idx}
                  type="button"
                  onClick={() => openSource(message.id, citeNum, src.document_id)}
                  className={`w-full text-left rounded-xl px-3.5 py-2.5 border transition-all cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 ${
                    isActive
                      ? 'bg-accent-soft/75 border-accent/55 shadow-[0_2px_10px_rgba(27,77,62,0.08)]'
                      : 'bg-surface border-border hover:border-border-hover hover:bg-paper'
                  }`}
                >
                  <div className="flex items-center justify-between gap-3 mb-1">
                    <div className="flex items-center gap-2 min-w-0">
                      <span
                        className={`inline-flex items-center justify-center px-1.5 h-5 rounded text-[10.5px] font-mono font-medium shrink-0 ${
                          isActive
                            ? 'bg-accent text-on-accent'
                            : 'bg-accent-soft text-accent-ink'
                        }`}
                      >
                        [{citeNum}]
                      </span>
                      <span className="text-[12.5px] font-medium text-ink truncate">
                        {sectionLabel}
                      </span>
                    </div>

                    <span className="px-1.5 py-0.5 rounded bg-sidebar text-[10.5px] font-mono text-muted tabular-nums shrink-0">
                      %{simPct}
                    </span>
                  </div>

                  <p className="text-[12.5px] text-ink-soft leading-relaxed line-clamp-2 pl-7">
                    {src.text}
                  </p>

                  <div className="mt-1.5 pl-7 flex items-center gap-1.5 text-[11px] text-muted">
                    <FileText className="size-3 shrink-0 opacity-70" />
                    <span className="truncate">
                      {src.document_title || src.filename}
                    </span>
                    <span>·</span>
                    <span className="font-mono shrink-0">
                      parça #{src.chunk_index}
                    </span>
                  </div>
                </button>
              )
            })}
          </div>
        )}
      </div>
    </article>
  )
})

export default AssistantMessage
