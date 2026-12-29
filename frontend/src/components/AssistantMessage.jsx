import { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";

const INLINE_PATTERN =
  /(\*\*[^*]+\*\*|`[^`]+`|\[(?:Kaynak|Source)\s+\d+(?:\s*,\s*(?:(?:Kaynak|Source)\s+)?\d+)*\])/gi

function renderInline(text, keyPrefix, activeCite, onCiteClick) {
  const parts = text.split(INLINE_PATTERN)

  return parts.map((part, i) => {
    const key = `${keyPrefix}-${i}`

    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={key} className="font-semibold text-ink" >
          {part.slice(2, -2)}
        </strong>
      )
    }

    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code
          key={key}
          className="px-1 py-0.5 rounded bg-sidebar text-[13px] font-mono text-ink"
        >
          {part.slice(1, -1)}
        </code>
      )
    }

    if (/^\[(?:Kaynak|Source)\s+/i.test(part)) {
      const nums = part.match(/\d+/g) || []

      return (
        <span key={key} className="inline-flex items-center gap-0.5 ml-1 align-super" >
          {nums.map((n) => {
            const num = Number(n)
            const isActive = activeCite == num

            return (
              <button
                key={`${key}-c${num}`}
                type="button"
                onClick={() => onCiteClick(num)}
                title={`Kaynak ${num}`}
                className={`inline-flex items-center justify-center px-1.5 min-w-4.5 h-4.5 
                  rounded text-[10px] font-mono font-medium transition-colors 
                  cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-accent40
                  ${isActive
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

function renderMarkdown(text, activeCite, onCiteClick) {
  const lines = text.split('\n')
  const blocks = []
  let listItems = []

  const flushList = (idx) => {

    if (listItems.length == 0) return

    blocks.push(
      <ul key={`ul-${idx}`} className="space-y-2 pl-4 list-disc marker:text-muted/60">
        {listItems.map((item, j) => (
          <li key={j}>
            {renderInline(item, `li-${idx}-${j}`, activeCite, onCiteClick)}
          </li>
        ))}
      </ul>,
    )

    listItems = []

  }

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim()

    if (!line) {
      flushList(idx)
      return
    }

    const bulletMatch = line.match(/^(?:[-*]|\d+\.)\s+(.*)$/)

    if (bulletMatch) {
      listItems.push(bulletMatch[1])
      return
    }

    flushList(idx)
    blocks.push(
      <p key={`p-${idx}`}>
        {renderInline(line, `p-${idx}`, activeCite, onCiteClick)}
      </p>
    )
  })

  flushList(lines.length)

  return blocks
}

export default function AssistantMessage({ message, activeSourceKey, onSelectSource }) {
  const [expanded, setExpanded] = useState(false)
  const sources = message.sources || []

  const activeCite = activeSourceKey?.msgId == message.id ? activeSourceKey.citeIndex : null

  const handleCiteClick = (citeNum) => {
    const hit = sources[citeNum - 1]

    if (!hit) return

    setExpanded(true)
    onSelectSource(message, citeNum)
  }

  const modeLabel = message.searchMode == 'vector' ? 'vektör' : 'hibrit'

  return (
    <article className="flex flex-col gap-3">

      {/* Kutusuz, doğrudan zemin üstünde okuma alanı */}
      <div className="text-[14.5px] leading-[1.72] text-ink space-y-3">
        {renderMarkdown(message.answer, activeCite, handleCiteClick)}
      </div>

      {/* Sessiz kaynak satırı ve model bilgisi */}
      <div className="pt-1 flex flex-col gap-2">
        <div className="flex items-center justify-between gap-3">
          {sources.length > 0 ? (
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className="inline-flex items-center gap-1.5 text-[12px] font-medium
              text-accent-ink opacity-85 hover:opacity-100 transition-opacity
              cursor-pointer focus:outline-none"
            >
              {expanded ? (
                <ChevronDown className="size-3.5" />
              ) : (
                <ChevronRight className="size-3.5" />
              )}

              {sources.length} kaynak
            </button>
          ) : (
            <span className="text*[12px] text-muted">Kaynak eşleşmedi</span>
          )}

          <span className="text-[11px] font-mono text-muted truncate">
            {message.model} · {modeLabel}
          </span>

        </div>

        {expanded && sources.length > 0 && (
          <div className="pl-3.5 mt-1 space-y-1.5 border-l-2 border-accent-soft">
            {sources.map((src, idx) => {
              const citeNum = idx + 1
              const isActive = activeCite == citeNum
              const sectionLabel = src.section_path?.length
                ? src.section_path[src.section_path.length - 1]
                : src.document_title

              return (
                <button
                  key={src.id ?? idx}
                  type="button"
                  onClick={() => onSelectSource(message, citeNum)}
                  className={`w-full text-left rounded-lg px-3 py-2 text-[12.5px]
                    leading-relaxed transition-colors cursor-pointer focus:outline-none
                    focus-visible:ring-2 focus-visible:ring-accent/40
                    ${isActive ? 'bg-accent-soft' : 'hover:bg-sidebar/70'
                    }`}
                >
                  <div className="flex items-baseline justify-between gap-3 mb-0.5">
                    <span className="font-medium text-ink truncate">
                      <span className="mr-1.5 text-[11px] font-mono text-accent-ink">
                        [{citeNum}]
                        {sectionLabel}
                      </span>
                    </span>
                    <span className="text-[10.5px] font-mono text-muted tabular-nums shrink-0">
                      {src.similarity.toFixed(2)}
                    </span>
                  </div>
                  <p className="text-ink-soft line-clamp-2">{src.text}</p>
                </button>
              )
            })}
          </div>
        )}
      </div>
    </article>
  )
}