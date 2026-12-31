import { useEffect, useRef, useState } from 'react'
import {
  ArrowLeft,
  ArrowUp,
  Check,
  FileText,
  FolderOpen,
  Layers,
  Loader2,
  Paperclip,
  Plus,
  Search,
  X,
} from 'lucide-react'

export default function Composer({
  value,
  onChange,
  onSubmit,
  disabled,
  locked = false,
  uploading,
  documents = [],
  selectedDocId = null,
  onSelectDoc,
  onClearDoc,
  onPreviewDoc,
  onPickFile,
  searchMode,
  onSearchModeChange,
  provider,
  onProviderChange,
  centered = false,
}) {
  const [menuOpen, setMenuOpen] = useState(false)
  const [menuView, setMenuView] = useState('root') // 'root' | 'library'
  const [docSearch, setDocSearch] = useState('')
  const menuContainerRef = useRef(null)

  const canSend = value.trim().length > 0 && !disabled && !locked
  const selectedDoc =
    selectedDocId && selectedDocId !== 'all'
      ? documents.find((d) => d.id === selectedDocId) || null
      : null

  const closeMenu = () => {
    setMenuOpen(false)
    setMenuView('root')
    setDocSearch('')
  }

  useEffect(() => {
    if (!menuOpen) return

    const handleClickOutside = (e) => {
      if (menuContainerRef.current && !menuContainerRef.current.contains(e.target)) {
        closeMenu()
      }
    }

    const handleEscape = (e) => {
      if (e.key === 'Escape') closeMenu()
    }

    document.addEventListener('mousedown', handleClickOutside)
    document.addEventListener('keydown', handleEscape)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleEscape)
    }
  }, [menuOpen])

  const filteredDocs = docSearch.trim()
    ? documents.filter((d) =>
        `${d.title} ${d.filename}`.toLowerCase().includes(docSearch.trim().toLowerCase())
      )
    : documents

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      if (canSend) onSubmit()
    }
  }

  const placeholderText = locked
    ? 'Başlamak için + ile bir belge ekle veya dosyayı sürükleyip bırak…'
    : selectedDoc
      ? `"${selectedDoc.title}" hakkında bir soru sor…`
      : 'Tüm belgeler hakkında bir soru sor…'

  return (
    <div className={centered ? 'w-full' : 'px-7 pb-5 pt-2 shrink-0'}>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (canSend) onSubmit()
        }}
        className="w-full max-w-3xl mx-auto rounded-2xl bg-surface border border-border px-4 pt-3 pb-2.5 shadow-[0_2px_14px_rgba(27,27,24,0.045)] focus-within:border-border-hover transition-colors"
      >
        {/* Ekli belge referans etiketi */}
        {selectedDocId !== null && (
          <div className="mb-2 flex items-center gap-1.5 flex-wrap">
            <div className="inline-flex items-center gap-1.5 max-w-full rounded-lg bg-accent-soft/85 border border-accent/25 pl-2.5 pr-1.5 py-1 text-[12px] text-accent-ink">
              {selectedDocId === 'all' ? (
                <>
                  <Layers className="size-3.5 shrink-0 opacity-80" />
                  <span className="font-medium truncate">
                    Tüm belgeler ({documents.length})
                  </span>
                </>
              ) : (
                <button
                  type="button"
                  onClick={() => selectedDoc && onPreviewDoc?.(selectedDoc.id)}
                  title="Belgeyi önizle"
                  className="inline-flex items-center gap-1.5 min-w-0 hover:underline cursor-pointer"
                >
                  <FileText className="size-3.5 shrink-0 opacity-80" />
                  <span className="font-medium truncate max-w-[260px]">
                    {selectedDoc?.title || 'Seçili belge'}
                  </span>
                </button>
              )}

              <button
                type="button"
                onClick={onClearDoc}
                disabled={disabled}
                title="Belge seçimini kaldır"
                aria-label="Belge seçimini kaldır"
                className="p-0.5 rounded hover:bg-accent/15 transition-colors cursor-pointer disabled:opacity-40"
              >
                <X className="size-3" />
              </button>
            </div>
          </div>
        )}

        <textarea
          rows={2}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={disabled}
          placeholder={placeholderText}
          className="w-full resize-none bg-transparent text-[14.5px] leading-relaxed text-ink outline-none placeholder:text-muted/80 disabled:opacity-60"
        />

        <div className="flex items-center justify-between gap-2 mt-1 pt-1">
          <div className="flex items-center gap-1.5 flex-wrap">
            {/* + Popover menüsü */}
            <div ref={menuContainerRef} className="relative">
              <button
                type="button"
                onClick={() => {
                  if (menuOpen) {
                    closeMenu()
                  } else {
                    setMenuView('root')
                    setMenuOpen(true)
                  }
                }}
                disabled={disabled || uploading}
                title="Belge ekle"
                aria-label="Belge ekle"
                aria-expanded={menuOpen}
                className={`size-7 rounded-lg flex items-center justify-center transition-colors cursor-pointer disabled:opacity-45 ${
                  menuOpen
                    ? 'bg-accent-soft text-accent-ink'
                    : 'text-ink-soft hover:bg-sidebar'
                }`}
              >
                {uploading ? (
                  <Loader2 className="size-4 animate-spin text-accent" />
                ) : menuOpen ? (
                  <X className="size-4" />
                ) : (
                  <Plus className="size-4" />
                )}
              </button>

              {menuOpen && (
                <div
                  className={`absolute left-0 z-40 w-68 rounded-2xl bg-paper border border-border shadow-[0_12px_36px_rgba(30,28,24,0.12)] overflow-hidden animate-[fadeIn_120ms_ease-out] ${
                    centered ? 'top-full mt-2' : 'bottom-full mb-2'
                  }`}
                >
                  {menuView === 'root' ? (
                    <div className="p-1.5 space-y-0.5">
                      <button
                        type="button"
                        onClick={() => {
                          closeMenu()
                          onPickFile()
                        }}
                        className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-left text-[13px] text-ink hover:bg-sidebar/80 transition-colors cursor-pointer"
                      >
                        <Paperclip className="size-4 text-accent shrink-0" />
                        <div className="min-w-0">
                          <p className="font-medium leading-tight">Dosya yükle</p>
                          <p className="text-[11px] text-muted mt-0.5">
                            Bilgisayardan .pdf veya .docx
                          </p>
                        </div>
                      </button>

                      <button
                        type="button"
                        onClick={() => setMenuView('library')}
                        className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-left text-[13px] text-ink hover:bg-sidebar/80 transition-colors cursor-pointer"
                      >
                        <FolderOpen className="size-4 text-accent shrink-0" />
                        <div className="min-w-0 flex-1">
                          <p className="font-medium leading-tight">Belgelerimden ekle</p>
                          <p className="text-[11px] text-muted mt-0.5">
                            {documents.length > 0
                              ? `${documents.length} kayıtlı belgeden seç`
                              : 'Henüz kayıtlı belge yok'}
                          </p>
                        </div>
                      </button>
                    </div>
                  ) : (
                    <div className="p-2 space-y-1.5">
                      <div className="flex items-center gap-1.5 px-1 pb-1 border-b border-border/80">
                        <button
                          type="button"
                          onClick={() => {
                            setMenuView('root')
                            setDocSearch('')
                          }}
                          title="Geri"
                          aria-label="Geri"
                          className="p-1 rounded-lg text-muted hover:text-ink hover:bg-sidebar transition-colors cursor-pointer"
                        >
                          <ArrowLeft className="size-3.5" />
                        </button>
                        <span className="text-[12px] font-medium text-ink">
                          Belgelerimden seç
                        </span>
                      </div>

                      {documents.length > 4 && (
                        <div className="relative">
                          <Search className="size-3.5 text-muted absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                          <input
                            autoFocus
                            type="text"
                            value={docSearch}
                            onChange={(e) => setDocSearch(e.target.value)}
                            placeholder="Belge ara…"
                            className="w-full rounded-lg bg-surface border border-border pl-8 pr-2.5 py-1.5 text-[12px] text-ink placeholder:text-muted/70 outline-none focus:border-accent"
                          />
                        </div>
                      )}

                      <div className="max-h-56 overflow-y-auto space-y-0.5">
                        {documents.length === 0 ? (
                          <div className="px-3 py-4 text-center space-y-2">
                            <p className="text-[12px] text-muted">
                              Kayıtlı belgen bulunmuyor.
                            </p>
                            <button
                              type="button"
                              onClick={() => {
                                closeMenu()
                                onPickFile()
                              }}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-accent text-on-accent text-[12px] font-medium hover:bg-accent-hover transition-colors cursor-pointer"
                            >
                              <Paperclip className="size-3.5" />
                              İlk belgeni yükle
                            </button>
                          </div>
                        ) : (
                          <>
                            {!docSearch.trim() && (
                              <button
                                type="button"
                                onClick={() => {
                                  onSelectDoc('all')
                                  closeMenu()
                                }}
                                className={`w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-[12.5px] text-left transition-colors cursor-pointer ${
                                  selectedDocId === 'all'
                                    ? 'bg-accent-soft text-accent-ink font-medium'
                                    : 'text-ink-soft hover:bg-sidebar/80'
                                }`}
                              >
                                <span className="flex items-center gap-2 truncate">
                                  <Layers className="size-3.5 shrink-0 opacity-75" />
                                  <span>Tüm belgeler ({documents.length})</span>
                                </span>
                                {selectedDocId === 'all' && (
                                  <Check className="size-3.5 text-accent shrink-0" />
                                )}
                              </button>
                            )}

                            {filteredDocs.map((doc) => {
                              const isSelected = selectedDocId === doc.id
                              return (
                                <button
                                  key={doc.id}
                                  type="button"
                                  onClick={() => {
                                    onSelectDoc(doc.id)
                                    closeMenu()
                                  }}
                                  className={`w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-[12.5px] text-left transition-colors cursor-pointer ${
                                    isSelected
                                      ? 'bg-accent-soft text-accent-ink font-medium'
                                      : 'text-ink-soft hover:bg-sidebar/80'
                                  }`}
                                >
                                  <span className="flex items-center gap-2 min-w-0">
                                    <FileText className="size-3.5 shrink-0 opacity-70" />
                                    <span className="truncate" title={doc.title}>
                                      {doc.title}
                                    </span>
                                  </span>
                                  {isSelected && (
                                    <Check className="size-3.5 text-accent shrink-0" />
                                  )}
                                </button>
                              )
                            })}

                            {filteredDocs.length === 0 && (
                              <p className="px-2.5 py-3 text-[12px] text-muted text-center">
                                Eşleşen belge yok.
                              </p>
                            )}
                          </>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>

            <select
              value={searchMode}
              onChange={(e) => onSearchModeChange(e.target.value)}
              disabled={disabled}
              aria-label="Arama modu"
              className="text-[12px] px-2 py-1 rounded-md bg-transparent text-ink-soft hover:bg-sidebar outline-none cursor-pointer transition-colors disabled:opacity-50"
            >
              <option value="hybrid">Hibrit arama</option>
              <option value="vector">Vektör arama</option>
            </select>

            <select
              value={provider}
              onChange={(e) => onProviderChange(e.target.value)}
              disabled={disabled}
              aria-label="LLM sağlayıcısı"
              className="text-[12px] px-2 py-1 rounded-md bg-transparent text-ink-soft hover:bg-sidebar outline-none cursor-pointer transition-colors disabled:opacity-50"
            >
              <option value="">Otomatik model</option>
              <option value="gemini">Gemini</option>
              <option value="groq">Groq</option>
              <option value="openrouter">OpenRouter</option>
            </select>
          </div>

          <button
            type="submit"
            disabled={!canSend}
            title={locked ? 'Önce + ile bir belge seç veya yükle' : 'Gönder'}
            aria-label="Gönder"
            className={`size-8 rounded-full flex items-center justify-center shrink-0 transition-colors ${
              canSend
                ? 'bg-accent hover:bg-accent-hover text-on-accent cursor-pointer'
                : 'bg-border text-muted cursor-not-allowed'
            }`}
          >
            {disabled ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <ArrowUp className="size-4" />
            )}
          </button>
        </div>
      </form>
    </div>
  )
}
