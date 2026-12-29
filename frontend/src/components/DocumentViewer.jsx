import { act, useEffect, useRef } from "react";
import { FileText, PanelRightClose } from "lucide-react";

export default function DocumentViewer({
  width,
  sources,
  activeCiteIndex,
  onSelectCite,
  onClose,
}) {
  const itemRefs = useRef({})

  useEffect(() => {
    if (!activeCiteIndex) return

    const el = itemRefs.current[activeCiteIndex]

    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  }, [activeCiteIndex, sources])

  const activeHit = activeCiteIndex ? sources[activeCiteIndex - 1] : null
  const headerTitle = activeHit?.filename || sources[0]?.filename || 'Kaynak görünümü'

  return (
    <section
      style={{ width: `${width}%` }}
      className="shrink-0 min-w-70 flex flex-col bg-viewer"
    >
      {/* Üst şerit */}
      <div className="px-4 py-3 border-b border-border bg-sidebar flex items-center justify-between gap-3 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <FileText className="size-3.5 shrink-0 text-accent" />
          <span className="text-[12.5px] font-medium text-ink truncate" title={headerTitle}>
            {headerTitle}
          </span>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {sources.length > 0 && (
            <span className="text-[11px] font-mono text-muted tabular-nums">
              {sources.length} parça
            </span>
          )}

          <button
            type="button"
            onClick={onClose}
            title="Paneli kapat"
            aria-label="Kaynak panelini kapat"
            className="p-1 rounded text-ink-soft hoveR:bg-border/70 transition-colors cursor-pointer"
          >
            <PanelRightClose className="size-3.5" />
          </button>
        </div>

      </div>

      {/* Kağıt görünümü */}
      <div className="flex-1 overflow-y-auto p-5">
        {sources.length == 0 ? (
          <div className="h-full flex items-center justify-center text-center px-6">
            <p className="text-[13px] text-muted leading-relaxed max-w-xs">
              Bir cevaptaki <span className="font-mono text-accent-ink">[1]</span>
              etiketine veya kaynak satırına tıkladığında eşleşen metin parçaları burada açılır.
            </p>
          </div>
        ) : (
          <div className="rounded-xl bg-paper p-6 min-h-full space-y-4 shadow-[0_2px_18px_rgba(28,27,24,0.06)]">
            <div className="pb-3.5 border-b border-border">
              <p className="text-[10.5px] uppercase tracking-widest text-muted font-mono mb-1">
                Eşleşen kaynak parçaları
              </p>
              <h3 className="font-display text-lg font-normal text-ink leading-snug">
                {activeHit?.document_title || sources[0]?.document_title}
              </h3>
            </div>

            {sources.map((src, idx) => {
              const citeNum = idx + 1
              const isActive = activeCiteIndex == citeNum
              const sectionText = src.section_path?.length ? src.section_path.join(' > ') : src.document_title

              return (
                <div
                  key={src.id ?? idx}
                  ref={(el) => {
                    itemRefs.current[citeNum] = el
                  }}
                  onClick={() => onSelectCite(citeNum)}
                  className={`rounded-lg px-4 py-3.5 border-l-[3px] transition-colors cursor-pointer
                    ${isActive
                      ? 'bg-accent-soft border-accent'
                      : 'bg-transparent border-transparent hover:bg-bg/70'
                    }`}
                >
                  <div className="flex items-baseline justify-between gap-2 mb-1.5">

                    <h4 className={`text-[13px] font-semibold leading-snug 
                    ${isActive ? 'text-accent-ink' : 'text-ink'}`}>
                      <span className="font-mono text-[11px] mr-1.5 text-accent-ink">
                        [{citeNum}]
                      </span>
                      {sectionText}
                    </h4>
                  </div>

                  <p className="text-[13.5px] leading-[1.72] text-ink-soft whitespace-pre-wrap">
                    {src.text}
                  </p>

                  <div className="mt-2.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[10.5px]
                  font-mono text-muted tabluar-nums">
                    <span>chunk #{src.chunk_index}</span>
                    <span>·</span>
                    <span>{src.token_count}</span>
                    <span>·</span>
                    <span>sim {src.similarity.toFixed(3)}</span>
                    {src.rrf_score != null && src.rrf_score != undefined &&
                      (
                        <>
                          <span>·</span>
                          <span>rrf {src.rrf_score.toFixed(3)}</span>
                        </>
                      )}

                  </div>
                </div>
              )
            })}

            <p className="pt-3 text-[11px] border-t border-border text-muted">
              Tam belge önizlemesi (PDF/DOCX dosya saklama) sonraki backend adımında buraya bağlanabilir.

            </p>

          </div>
        )}
      </div>

    </section>

  )
}