import { useEffect, useRef, useState } from 'react'
import { renderAsync } from 'docx-preview'
import { Download, FileText, Loader2, PanelRightClose } from 'lucide-react'
import { getDocumentFileUrl } from '../api/docrag.js'
import { useDocumentChunks } from '../hooks/useDocuments.js'
import { useUiStore } from '../stores/useUiStore.js'

function DocxPreview({ doc, onFallbackToText }) {
  const containerRef = useRef(null)
  const [status, setStatus] = useState('loading') // 'loading' | 'ready' | 'error'
  const [errorMsg, setErrorMsg] = useState(null)

  useEffect(() => {
    if (!doc?.id) return

    const controller = new AbortController()
    let active = true

    fetch(getDocumentFileUrl(doc.id), {
      credentials: 'include',
      signal: controller.signal,
    })
      .then((res) => {
        if (!res.ok) {
          throw new Error(`Dosya alınamadı (${res.status})`)
        }
        return res.blob()
      })
      .then(async (blob) => {
        if (!active || !containerRef.current) return
        containerRef.current.innerHTML = ''
        await renderAsync(blob, containerRef.current, undefined, {
          inWrapper: true,
          ignoreWidth: true,
          ignoreHeight: true,
          breakPages: true,
          useBase64URL: true,
          className: 'docrag-docx',
        })
        if (active) setStatus('ready')
      })
      .catch((err) => {
        if (!active || err.name === 'AbortError') return
        setErrorMsg(err.message || 'DOCX önizlemesi oluşturulamadı.')
        setStatus('error')
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [doc?.id])

  if (status === 'error') {
    return (
      <div className="flex-1 flex items-center justify-center p-6">
        <div className="max-w-xs text-center space-y-3 bg-paper rounded-xl p-6 border border-border">
          <p className="text-[13.5px] font-medium text-ink">{doc.title}</p>
          <p className="text-[12.5px] text-muted leading-relaxed">
            {errorMsg || 'DOCX önizlenemedi.'} Dosyayı indirebilir veya Metin
            sekmesinden okuyabilirsin.
          </p>
          <div className="flex items-center justify-center gap-2 pt-1">
            <a
              href={getDocumentFileUrl(doc.id, true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-accent hover:bg-accent-hover text-on-accent text-[12px] font-medium transition-colors"
            >
              <Download className="size-3.5" />
              İndir
            </a>
            <button
              type="button"
              onClick={onFallbackToText}
              className="px-3 py-1.5 rounded-lg border border-border hover:bg-bg text-[12px] text-ink-soft cursor-pointer transition-colors"
            >
              Metin görünümü
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="relative flex-1 min-h-0 overflow-auto bg-viewer">
      {status === 'loading' && (
        <div className="absolute inset-0 z-10 flex items-center justify-center gap-2 bg-viewer/90 text-[13px] text-muted">
          <Loader2 className="size-4 animate-spin text-accent" />
          <span>DOCX önizleme hazırlanıyor…</span>
        </div>
      )}
      <div ref={containerRef} className="docrag-docx-host p-4 min-h-full" />
    </div>
  )
}

export default function DocumentViewer({
  doc,
  highlightedChunkIndex,
  activeHit,
  isResizing,
}) {
  const width = useUiStore((s) => s.viewerWidth)
  const viewMode = useUiStore((s) => s.viewerMode)
  const setViewerMode = useUiStore((s) => s.setViewerMode)
  const closeViewer = useUiStore((s) => s.closeViewer)

  const chunkRefs = useRef({})

  const docId = doc?.id ?? null
  const lowerName = doc?.filename?.toLowerCase() ?? ''
  const isPdf = lowerName.endsWith('.pdf')
  const isDocx = lowerName.endsWith('.docx')
  const hasFile = Boolean(doc?.has_file)

  const {
    data: chunks = [],
    isPending: loadingChunks,
    isError: isChunkError,
    error: chunkErrorObj,
  } = useDocumentChunks(docId, viewMode === 'text')

  // Metin modunda ilgili chunk'a kaydır
  useEffect(() => {
    if (
      viewMode !== 'text' ||
      highlightedChunkIndex === null ||
      highlightedChunkIndex === undefined
    ) {
      return
    }
    const el = chunkRefs.current[highlightedChunkIndex]
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  }, [viewMode, highlightedChunkIndex, chunks])

  return (
    <section
      style={{ width: `${width}%` }}
      className="shrink-0 min-w-70 flex flex-col bg-viewer"
    >
      {/* Üst şerit */}
      <div className="px-4 py-2.5 border-b border-border bg-sidebar flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <FileText className="size-3.5 shrink-0 text-accent" />
          <span
            className="text-[12.5px] font-medium text-ink truncate"
            title={doc?.filename || 'Belge görünümü'}
          >
            {doc?.filename || 'Belge görünümü'}
          </span>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          {doc && (
            <div className="inline-flex rounded-md bg-bg p-0.5 border border-border">
              <button
                type="button"
                onClick={() => setViewerMode('original')}
                className={`px-2 py-0.5 rounded text-[11px] font-medium cursor-pointer transition-colors ${viewMode === 'original'
                  ? 'bg-paper text-accent-ink'
                  : 'text-muted hover:text-ink'
                  }`}
              >
                Orijinal
              </button>
              <button
                type="button"
                onClick={() => setViewerMode('text')}
                className={`px-2 py-0.5 rounded text-[11px] font-medium cursor-pointer transition-colors ${viewMode === 'text'
                  ? 'bg-paper text-accent-ink'
                  : 'text-muted hover:text-ink'
                  }`}
              >
                Metin
              </button>
            </div>
          )}

          {doc && hasFile && (
            <a
              href={getDocumentFileUrl(doc.id, true)}
              title="Orijinal dosyayı indir"
              aria-label="Orijinal dosyayı indir"
              className="p-1 rounded text-ink-soft hover:bg-border/70 transition-colors"
            >
              <Download className="size-3.5" />
            </a>
          )}

          <button
            type="button"
            onClick={closeViewer}
            title="Paneli kapat"
            aria-label="Belge panelini kapat"
            className="p-1 rounded text-ink-soft hover:bg-border/70 transition-colors cursor-pointer"
          >
            <PanelRightClose className="size-3.5" />
          </button>
        </div>
      </div>

      {/* İçerik */}
      {!doc ? (
        <div className="flex-1 flex items-center justify-center text-center px-6">
          <p className="text-[13px] text-muted leading-relaxed max-w-xs">
            Sol panelden bir belge seç veya cevaptaki{' '}
            <span className="font-mono text-accent-ink">[1]</span> etiketine
            tıkla.
          </p>
        </div>
      ) : viewMode === 'original' ? (
        <div className="flex-1 min-h-0 flex flex-col">
          {hasFile && isPdf ? (
            <iframe
              src={getDocumentFileUrl(doc.id)}
              title={doc.title}
              className={`w-full h-full border-0 bg-paper ${isResizing ? 'pointer-events-none' : ''
                }`}
            />
          ) : hasFile && isDocx ? (
            <DocxPreview
              key={doc.id}
              doc={doc}
              onFallbackToText={() => setViewerMode('text')}
            />
          ) : (
            <div className="flex-1 flex items-center justify-center p-6">
              <div className="max-w-xs text-center space-y-3 bg-paper rounded-xl p-6 border border-border">
                <p className="text-[13.5px] font-medium text-ink">
                  {doc.title}
                </p>
                <p className="text-[12.5px] text-muted leading-relaxed">
                  {hasFile
                    ? 'Tarayıcı bu dosya türünü doğrudan çizemiyor. İndirebilir veya Metin sekmesinden vurgulu okuyabilirsin.'
                    : 'Bu belge dosya saklama eklenmeden önce yüklendiği için orijinal kopyası veritabanında yok. Silip yeniden yükleyebilir veya Metin sekmesini kullanabilirsin.'}
                </p>
                <div className="flex items-center justify-center gap-2 pt-1">
                  {hasFile && (
                    <a
                      href={getDocumentFileUrl(doc.id, true)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-accent hover:bg-accent-hover text-on-accent text-[12px] font-medium transition-colors"
                    >
                      <Download className="size-3.5" />
                      İndir
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() => setViewerMode('text')}
                    className="px-3 py-1.5 rounded-lg border border-border hover:bg-bg text-[12px] text-ink-soft cursor-pointer transition-colors"
                  >
                    Metin görünümü
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="flex-1 overflow-y-auto p-5">
          {loadingChunks ? (
            <div className="h-full flex items-center justify-center gap-2 text-[13px] text-muted">
              <Loader2 className="size-4 animate-spin text-accent" />
              <span>Belge yükleniyor…</span>
            </div>
          ) : isChunkError ? (
            <div className="rounded-xl bg-danger-soft px-4 py-3 text-[13px] text-danger">
              {chunkErrorObj?.message || 'Belge metni yüklenemedi.'}
            </div>
          ) : (
            <div className="rounded-xl bg-paper p-6 min-h-full space-y-4 shadow-[0_2px_18px_rgba(28,27,24,0.06)]">
              <div className="pb-3.5 border-b border-border flex items-baseline justify-between gap-2">
                <h3 className="font-display text-lg font-normal text-ink leading-snug">
                  {doc.title}
                </h3>
                <span className="text-[10.5px] font-mono text-muted shrink-0 tabular-nums">
                  {chunks.length} parça
                </span>
              </div>

              {chunks.map((chunk) => {
                const isActive = highlightedChunkIndex === chunk.chunk_index
                const sectionText = chunk.section_path?.length
                  ? chunk.section_path.join(' › ')
                  : ''

                return (
                  <div
                    key={chunk.id}
                    ref={(el) => {
                      chunkRefs.current[chunk.chunk_index] = el
                    }}
                    className={`rounded-lg px-4 py-3 border-l-[3px] transition-colors ${isActive
                      ? 'bg-accent-soft border-accent'
                      : 'bg-transparent border-transparent'
                      }`}
                  >
                    {sectionText && (
                      <p
                        className={`text-[11.5px] font-medium mb-1 ${isActive ? 'text-accent-ink' : 'text-muted'
                          }`}
                      >
                        {sectionText}
                      </p>
                    )}

                    <p className="text-[13.5px] leading-[1.72] text-ink-soft whitespace-pre-wrap">
                      {chunk.text}
                    </p>

                    <div className="mt-2 flex flex-wrap items-center gap-x-2 text-[10.5px] font-mono text-muted tabular-nums">
                      <span>chunk #{chunk.chunk_index}</span>
                      <span>·</span>
                      <span>{chunk.token_count} tok</span>
                      {isActive && activeHit && (
                        <>
                          <span>·</span>
                          <span>sim {activeHit.similarity.toFixed(3)}</span>
                          {activeHit.rrf_score !== null &&
                            activeHit.rrf_score !== undefined && (
                              <>
                                <span>·</span>
                                <span>rrf {activeHit.rrf_score.toFixed(3)}</span>
                              </>
                            )}
                          {activeHit.rerank_score !== null &&
                            activeHit.rerank_score !== undefined && (
                              <>
                                <span>·</span>
                                <span>
                                  rerank {activeHit.rerank_score.toFixed(2)}
                                </span>
                              </>
                            )}
                        </>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
