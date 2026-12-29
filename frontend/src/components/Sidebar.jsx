import { FileText, Layers, PanelLeftClose, Plus, Trash2 } from 'lucide-react'

export default function Sidebar({
  documents,
  selectedDocId,
  onSelectDoc,
  onOpenUpload,
  onDeleteDoc,
  deletingId,
  onClose,
  health
}) {

  const totalChunks = documents.reduce((sum, doc) => sum + doc.chunk_count, 0)
  const modelLabel = health?.embedding_model?.split('/').pop() || 'EmbeddingGemma-2'
  const dimLabel = health?.embedding_dim ? `${health.embedding_dim}d` : '768d'

  return (
    <aside className='w-60 shrink-0 flex flex-col px-3.5 py-5 bg-sidebar border-r border-border'>

      {/* Marka + kapatma */}
      <div className='px-2 mb-5 flex items-center justify-between gap-2'>
        <h1 className='font-display text-[22px] leading-none font-normal tracking-tight text-accent'>
          docrag
        </h1>
        <button
          type='button'
          onClick={onClose}
          title='Sol paneli gizle'
          aria-label='Sol paneli gizle'
          className='p-1.5 rounded-lg text-ink-soft hover:bg-border/70 transition-colors cursor-pointer'
        >
          < PanelLeftClose className='size-4 opacity-75' />
        </button>
      </div>

      {/* Yükleme butonu */}
      <button
        type='button'
        onClick={onOpenUpload}
        className='flex items-center justify-center gap-2 w-full py-2 px-3 rounded-lg bg-accent 
        hover:bg-accent-hover text-on-accent text-[13px] font-medium mb-6 transition-colors cursor-pointer'
      >
        <Plus className='size-4' />
        Belge yükle
      </button>

      {/* Belge listesi */}
      <div className='flex-1 overflow-y-auto space-y-0.5 min-h-0'>
        <p className='px-2.5 mb-2 text-[11px] font-medium tracking-wide text-muted'>
          Belgeler
        </p>

        <button
          type='button'
          onClick={() => onSelectDoc(null)}
          className={`w-full flex items-center justify-between px-2.5 py-2 rounded-lg
            text-[13px] text-left transition-colors cursor-pointer 
            ${selectedDocId == null ? 'bg-sidebar-active text-accent-ink font-medium' : 'text-ink-soft hover:bg-border/45'}
            `}
        >
          <span className='flex items-center gap-2 truncate'>
            <Layers className='size-3.5 shrink-0 opacity-75' />
            Tüm belgeler
          </span>

          <span className='text-[11px] tabular-nums text-muted font-mono'>
            {documents.length}
          </span>
        </button>

        {documents.length == 0 && (
          <p className='px-2.5 py-4 text-[12px] text-muted leading-relaxed'>
            Henüz belge yok. Başlamak için bir .docx veya .pdf yükle
          </p>
        )}

        {documents.map((doc) => {
          const active = selectedDocId == doc.id
          const isDeleting = deletingId == doc.id

          return (
            <div
              key={doc.id}
              onClick={() => onSelectDoc(doc.id)}
              className={`group flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-[13px] transition-colors cursor-pointer
                ${active ? 'bg-sidebar-active text-accent-ink font-medium' : 'text-ink-soft hover:bg-border/45'}
                ${isDeleting ? 'opacity-50 pointer-events-none' : ''} `}
            >
              <span className='flex items-center gap-2 min-w-0'>
                <FileText className='size-3.5 shrink-0 opacity-70' />
                <span className='truncate' title={doc.title}>
                  {doc.title}
                </span>
              </span>

              <button
                type='button'
                onClick={(e) => {
                  e.stopPropagation()
                  onDeleteDoc(doc)
                }}
                title='Belgeyi sil'
                aria-label={`${doc.title} belgesini sil`}
                className='p-0.5 rounded opacity-0 
                group-hover:opacity-60 hover:opacity-100! 
                hover:text-danger transition-opacity cursor-pointer shrink-0'
              >
                <Trash2 className='size-3.5' />
              </button>
            </div>
          )
        })}
      </div>

      {/* Alt model bilgisi */}
      <div className='pt-3 mt-3 border-t border-border px-2 text-[11px] text-muted flex items-center justify-between gap-2'>
        <span className='truncate'>{modelLabel}</span>
        <span className='font-mono shrink-0'>{dimLabel}</span>
      </div>

    </aside>
  )
}