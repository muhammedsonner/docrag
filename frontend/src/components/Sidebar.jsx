import { useState } from 'react'
import { FileText, Layers, PanelLeftClose, Pencil, Plus, Trash2 } from 'lucide-react'

export default function Sidebar({
  width,
  documents,
  selectedDocId,
  onSelectDoc,
  onPickFile,
  onRenameDoc,
  onDeleteDoc,
  deletingId,
  uploading,
  onClose,
  health,
}) {
  const [editingId, setEditingId] = useState(null)
  const [editingTitle, setEditingTitle] = useState('')

  const modelLabel = health?.embedding_model?.split('/').pop() || 'EmbeddingGemma-2'
  const dimLabel = health?.embedding_dim ? `${health.embedding_dim}d` : '768d'

  const startEdit = (e, doc) => {
    e.stopPropagation()
    setEditingId(doc.id)
    setEditingTitle(doc.title)
  }

  const cancelEdit = () => {
    setEditingId(null)
    setEditingTitle('')
  }

  const commitEdit = async (doc) => {
    const clean = editingTitle.trim()
    cancelEdit()
    if (!clean || clean === doc.title) return
    await onRenameDoc(doc.id, clean)
  }

  return (
    <aside
      style={{ width: `${width}px` }}
      className="shrink-0 min-w-[180px] max-w-[420px] flex flex-col px-3.5 py-5 bg-sidebar"
    >
      {/* Marka + kapatma */}
      <div className="px-2 mb-6 flex items-center justify-between gap-2">
        <h1 className="font-display text-[22px] leading-none font-normal tracking-tight text-accent">
          docrag
        </h1>
        <button
          type="button"
          onClick={onClose}
          title="Sol paneli gizle"
          aria-label="Sol paneli gizle"
          className="p-1.5 rounded-lg text-ink-soft hover:bg-border/70 transition-colors cursor-pointer"
        >
          <PanelLeftClose className="size-4 opacity-75" />
        </button>
      </div>

      {/* Belge listesi */}
      <div className="flex-1 overflow-y-auto space-y-0.5 min-h-0">
        <div className="px-2.5 mb-2 flex items-center justify-between">
          <p className="text-[11px] font-medium tracking-wide text-muted">
            Belgeler
          </p>
          <button
            type="button"
            onClick={onPickFile}
            disabled={uploading}
            title="Belge yükle (.pdf / .docx)"
            aria-label="Belge yükle"
            className="p-0.5 rounded text-muted hover:text-accent hover:bg-border/60 transition-colors cursor-pointer disabled:opacity-40"
          >
            <Plus className="size-3.5" />
          </button>
        </div>

        <button
          type="button"
          onClick={() => onSelectDoc('all')}
          className={`w-full flex items-center justify-between px-2.5 py-2 rounded-lg text-[13px] text-left transition-colors cursor-pointer ${selectedDocId === 'all'
              ? 'bg-sidebar-active text-accent-ink font-medium'
              : 'text-ink-soft hover:bg-border/45'
            }`}
        >
          <span className="flex items-center gap-2 truncate">
            <Layers className="size-3.5 shrink-0 opacity-75" />
            Tüm belgeler
          </span>
          <span className="text-[11px] tabular-nums text-muted font-mono">
            {documents.length}
          </span>
        </button>

        {documents.length === 0 && (
          <p className="px-2.5 py-4 text-[12px] text-muted leading-relaxed">
            Henüz belge yok. Sohbet çubuğundaki + butonundan veya sürükleyerek belge yükleyebilirsin.
          </p>
        )}

        {documents.map((doc) => {
          const active = selectedDocId === doc.id
          const isDeleting = deletingId === doc.id
          const isEditing = editingId === doc.id

          return (
            <div
              key={doc.id}
              onClick={() => {
                if (!isEditing) onSelectDoc(doc.id)
              }}
              className={`group flex items-center justify-between gap-1.5 px-2.5 py-2 rounded-lg text-[13px] transition-colors cursor-pointer ${active
                  ? 'bg-sidebar-active text-accent-ink font-medium'
                  : 'text-ink-soft hover:bg-border/45'
                } ${isDeleting ? 'opacity-50 pointer-events-none' : ''}`}
            >
              <span className="flex items-center gap-2 min-w-0 flex-1">
                <FileText className="size-3.5 shrink-0 opacity-70" />
                {isEditing ? (
                  <input
                    autoFocus
                    type="text"
                    value={editingTitle}
                    onClick={(e) => e.stopPropagation()}
                    onChange={(e) => setEditingTitle(e.target.value)}
                    onBlur={() => commitEdit(doc)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') {
                        e.preventDefault()
                        commitEdit(doc)
                      } else if (e.key === 'Escape') {
                        cancelEdit()
                      }
                    }}
                    className="w-full min-w-0 rounded bg-paper px-1.5 py-0.5 text-[12.5px] font-normal text-ink border border-accent/50 outline-none"
                  />
                ) : (
                  <span className="truncate" title={doc.title}>
                    {doc.title}
                  </span>
                )}
              </span>

              {!isEditing && (
                <span className="flex items-center gap-0.5 shrink-0 opacity-0 group-hover:opacity-100 transition-opacity">
                  <button
                    type="button"
                    onClick={(e) => startEdit(e, doc)}
                    title="Yeniden adlandır"
                    aria-label={`${doc.title} belgesini yeniden adlandır`}
                    className="p-0.5 rounded text-muted hover:text-accent cursor-pointer"
                  >
                    <Pencil className="size-3" />
                  </button>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation()
                      onDeleteDoc(doc)
                    }}
                    title="Belgeyi sil"
                    aria-label={`${doc.title} belgesini sil`}
                    className="p-0.5 rounded text-muted hover:text-danger cursor-pointer"
                  >
                    <Trash2 className="size-3.5" />
                  </button>
                </span>
              )}
            </div>
          )
        })}
      </div>

      {/* Alt model bilgisi */}
      <div className="pt-3 mt-3 border-t border-border px-2 text-[11px] text-muted flex items-center justify-between gap-2">
        <span className="truncate">{modelLabel}</span>
        <span className="font-mono shrink-0">{dimLabel}</span>
      </div>
    </aside>
  )
}