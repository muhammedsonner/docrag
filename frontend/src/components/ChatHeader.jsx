import { useEffect, useRef, useState } from 'react'
import {
  ChevronDown,
  FileText,
  Layers,
  PanelRightClose,
  PanelRightOpen,
} from 'lucide-react'
import { useUiStore } from '../stores/useUiStore.js'

export default function ChatHeader({
  title,
  showViewerButton = true,
  conversationDocs = [],
  isAllDocsScope = false,
}) {
  const viewerOpen = useUiStore((s) => s.viewerOpen)
  const toggleViewer = useUiStore((s) => s.toggleViewer)
  const previewDoc = useUiStore((s) => s.previewDoc)

  const [docsOpen, setDocsOpen] = useState(false)
  const popoverRef = useRef(null)

  useEffect(() => {
    if (!docsOpen) return

    const handleClickOutside = (e) => {
      if (popoverRef.current && !popoverRef.current.contains(e.target)) {
        setDocsOpen(false)
      }
    }
    const handleEscape = (e) => {
      if (e.key === 'Escape') setDocsOpen(false)
    }

    document.addEventListener('mousedown', handleClickOutside)
    document.addEventListener('keydown', handleEscape)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleEscape)
    }
  }, [docsOpen])

  return (
    <header className="sticky top-0 z-20 bg-bg/92 backdrop-blur-sm px-7 pt-5 pb-3 shrink-0 flex items-center justify-between gap-3">
      <div className="flex items-center gap-2.5 min-w-0">
        <h2 className="font-display text-lg font-normal text-ink truncate">
          {title}
        </h2>

        {/* Aktif sohbete bağlı kilitli belge göstergesi (yalnızca okuma/önizleme) */}
        {conversationDocs.length === 1 && (
          <button
            type="button"
            onClick={() => previewDoc(conversationDocs[0].id)}
            title="Sohbete bağlı belgeyi önizle"
            className="hidden sm:inline-flex items-center gap-1.5 max-w-[220px] px-2 py-0.5 rounded-md bg-sidebar/90 border border-border text-[11.5px] text-ink-soft hover:text-accent-ink hover:border-border-hover transition-colors cursor-pointer shrink-0"
          >
            <FileText className="size-3 shrink-0 text-accent/80" />
            <span className="truncate">{conversationDocs[0].title}</span>
          </button>
        )}

        {conversationDocs.length > 1 && (
          <div ref={popoverRef} className="relative hidden sm:block shrink-0">
            <button
              type="button"
              onClick={() => setDocsOpen((v) => !v)}
              title="Sohbete bağlı belgeleri gör"
              className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-accent-soft/85 border border-accent/25 text-[11.5px] font-medium text-accent-ink hover:bg-accent-soft transition-colors cursor-pointer"
            >
              <Layers className="size-3 shrink-0 opacity-80" />
              <span>{conversationDocs.length} belge · karma</span>
              <ChevronDown className="size-3 opacity-70" />
            </button>

            {docsOpen && (
              <div className="absolute left-0 top-full mt-1.5 z-40 w-64 rounded-xl bg-paper border border-border p-1.5 shadow-[0_12px_32px_rgba(30,28,24,0.12)] animate-[fadeIn_100ms_ease-out]">
                <p className="px-2.5 py-1 text-[10.5px] font-medium text-muted">
                  Sohbete dahil belgeler (karma arama)
                </p>
                <div className="space-y-0.5 max-h-52 overflow-y-auto">
                  {conversationDocs.map((doc) => (
                    <button
                      key={doc.id}
                      type="button"
                      onClick={() => {
                        setDocsOpen(false)
                        previewDoc(doc.id)
                      }}
                      className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-left text-[12px] text-ink-soft hover:bg-sidebar/80 hover:text-ink transition-colors cursor-pointer"
                    >
                      <FileText className="size-3.5 shrink-0 text-accent/80" />
                      <span className="truncate" title={doc.title}>
                        {doc.title}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {isAllDocsScope && conversationDocs.length === 0 && (
          <span className="hidden sm:inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-sidebar/90 border border-border text-[11.5px] text-muted shrink-0">
            <Layers className="size-3 shrink-0 opacity-75" />
            <span>Tüm belgeler</span>
          </span>
        )}
      </div>

      {showViewerButton && (
        <button
          type="button"
          onClick={toggleViewer}
          title={viewerOpen ? 'Belge panelini gizle' : 'Belge panelini aç'}
          className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[12px] text-ink-soft hover:bg-border/60 transition-colors cursor-pointer shrink-0"
        >
          {viewerOpen ? (
            <PanelRightClose className="size-4 opacity-75" />
          ) : (
            <PanelRightOpen className="size-4 opacity-75" />
          )}
          <span>{viewerOpen ? 'Gizle' : 'Kaynak paneli'}</span>
        </button>
      )}
    </header>
  )
}
