import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import {
  ArrowLeft,
  ArrowUp,
  AtSign,
  Check,
  FileText,
  FolderOpen,
  Layers,
  Loader2,
  Mic,
  Paperclip,
  Plus,
  Search,
  Square,
  X,
} from 'lucide-react'
import {
  getConversationDocIds,
  useAddDocumentsToConversation,
  useConversations,
} from '../hooks/useConversations.js'
import { useDocuments } from '../hooks/useDocuments.js'
import { useVoiceRecorder } from '../hooks/useVoiceRecorder.js'
import { useUiStore } from '../stores/useUiStore.js'

const MIN_TEXTAREA_HEIGHT = 48
const MAX_TEXTAREA_HEIGHT = 180

function detectMention(text, caretPos) {
  const before = text.slice(0, caretPos)
  const match = /(?:^|\s)@([^@\n]{0,40})$/.exec(before)
  if (!match) return null
  const query = match[1]
  // Çift boşluk varsa kullanıcı artık mention yazmayı bitirmiştir
  if (query.includes('  ')) return null
  const start = caretPos - query.length - 1
  return { query, start, end: caretPos }
}

function getDocExtBadge(filename = '') {
  const lower = filename.toLowerCase()
  if (lower.endsWith('.pdf')) return 'PDF'
  if (lower.endsWith('.docx')) return 'DOCX'
  return 'BELGE'
}

export default function Composer({
  onSubmit,
  onPickFile,
  disabled = false,
  centered = false,
}) {
  const { conversationId } = useParams()
  const isExistingChat = Boolean(conversationId)

  const { data: documents = [] } = useDocuments()
  const { data: conversations = [] } = useConversations()
  const addDocsMutation = useAddDocumentsToConversation()

  const draftDocIds = useUiStore((s) => s.draftDocIds)
  const draftAllDocs = useUiStore((s) => s.draftAllDocs)
  const toggleDraftDoc = useUiStore((s) => s.toggleDraftDoc)
  const removeDraftDoc = useUiStore((s) => s.removeDraftDoc)
  const setDraftAllDocs = useUiStore((s) => s.setDraftAllDocs)
  const clearDraftScope = useUiStore((s) => s.clearDraftScope)
  const previewDoc = useUiStore((s) => s.previewDoc)
  const searchMode = useUiStore((s) => s.searchMode)
  const setSearchMode = useUiStore((s) => s.setSearchMode)
  const provider = useUiStore((s) => s.provider)
  const setProvider = useUiStore((s) => s.setProvider)
  const uploading = useUiStore((s) => Boolean(s.uploadingFileName))
  const showNotice = useUiStore((s) => s.showNotice)

  const [draft, setDraft] = useState('')
  const [mentionedDocs, setMentionedDocs] = useState([]) // [{ id, title }]
  const [mentionState, setMentionState] = useState(null) // { query, start, end } | null
  const [mentionIndex, setMentionIndex] = useState(0)

  const voice = useVoiceRecorder({
    onTranscribed: (text) => {
      setDraft((prev) => {
        const trimmed = prev.trimEnd()
        return trimmed ? `${trimmed} ${text}` : text
      })
      requestAnimationFrame(() => {
        const el = textareaRef.current
        if (!el) return
        el.focus()
        const len = el.value.length
        el.setSelectionRange(len, len)
      })
    },
    onError: (msg) => {
      showNotice(msg, 'error')
    },
  })

  const formatRecTime = (sec) => {
    const m = Math.floor(sec / 60)
    const s = String(sec % 60).padStart(2, '0')
    return `${m}:${s}`
  }

  const [menuOpen, setMenuOpen] = useState(false)
  const [menuView, setMenuView] = useState('root') // 'root' | 'library'
  const [docSearch, setDocSearch] = useState('')

  const menuContainerRef = useRef(null)
  const mentionContainerRef = useRef(null)
  const textareaRef = useRef(null)

  const activeConversation = isExistingChat
    ? conversations.find((c) => c.id === conversationId) || null
    : null
  const activeConvDocIds = isExistingChat
    ? getConversationDocIds(activeConversation)
    : []
  const activeConvIsAllDocs = Boolean(
    isExistingChat && activeConversation && activeConvDocIds.length === 0
  )

  const draftDocs = draftDocIds
    .map((id) => documents.find((d) => d.id === id))
    .filter(Boolean)

  // Mevcut sohbette belge kapsamı zaten kilitli; yeni sohbette + veya @ ile belge seçilmiş olmalı
  const hasScope = isExistingChat
    ? true
    : draftAllDocs || draftDocs.length > 0 || mentionedDocs.length > 0
  const locked = !hasScope
  const canSend = draft.trim().length > 0 && !disabled && !locked

  // @ mention havuzu: mevcut sohbette yalnızca o sohbete ekli belgeler (tüm belgeler sohbetiyse tümü)
  const mentionPool = isExistingChat
    ? activeConvIsAllDocs
      ? documents
      : documents.filter((d) => activeConvDocIds.includes(d.id))
    : draftDocs.length > 0
      ? draftDocs
      : documents

  // @ mention filtresi
  const filteredMentionDocs = mentionState
    ? mentionPool.filter((d) => {
        const q = mentionState.query.trim().toLowerCase()
        if (!q) return true
        return `${d.title} ${d.filename}`.toLowerCase().includes(q)
      })
    : []

  const showMentionMenu = Boolean(mentionState && mentionPool.length > 0)
  const safeMentionIndex =
    filteredMentionDocs.length > 0
      ? Math.min(mentionIndex, filteredMentionDocs.length - 1)
      : 0

  // Metin kutusu içeriğine göre otomatik büyür (auto-grow)
  useLayoutEffect(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    const nextHeight = Math.min(
      MAX_TEXTAREA_HEIGHT,
      Math.max(MIN_TEXTAREA_HEIGHT, el.scrollHeight)
    )
    el.style.height = `${nextHeight}px`
  }, [draft])

  const closeMenu = () => {
    setMenuOpen(false)
    setMenuView('root')
    setDocSearch('')
  }

  useEffect(() => {
    if (!menuOpen && !showMentionMenu) return

    const handleClickOutside = (e) => {
      if (
        menuOpen &&
        menuContainerRef.current &&
        !menuContainerRef.current.contains(e.target)
      ) {
        closeMenu()
      }
      if (
        showMentionMenu &&
        mentionContainerRef.current &&
        !mentionContainerRef.current.contains(e.target) &&
        e.target !== textareaRef.current
      ) {
        setMentionState(null)
      }
    }

    const handleEscape = (e) => {
      if (e.key === 'Escape') {
        if (menuOpen) closeMenu()
        if (showMentionMenu) setMentionState(null)
      }
    }

    document.addEventListener('mousedown', handleClickOutside)
    document.addEventListener('keydown', handleEscape)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleEscape)
    }
  }, [menuOpen, showMentionMenu])

  const handleSelectMention = (doc) => {
    if (!mentionState) return
    const nextDraft =
      draft.slice(0, mentionState.start) + draft.slice(mentionState.end)
    const nextCaret = mentionState.start

    setDraft(nextDraft)
    setMentionState(null)
    setMentionIndex(0)
    setMentionedDocs((prev) =>
      prev.some((item) => item.id === doc.id)
        ? prev
        : [...prev, { id: doc.id, title: doc.title }]
    )

    requestAnimationFrame(() => {
      const el = textareaRef.current
      if (!el) return
      el.focus()
      el.setSelectionRange(nextCaret, nextCaret)
    })
  }

  const removeMentionedDoc = (docId) => {
    setMentionedDocs((prev) => prev.filter((item) => item.id !== docId))
  }

  const handleTextareaChange = (e) => {
    const val = e.target.value
    const caret = e.target.selectionStart ?? val.length
    setDraft(val)

    const detected = detectMention(val, caret)
    setMentionState(detected)
    setMentionIndex(0)
  }

  const handleLibraryDocClick = (doc) => {
    if (isExistingChat) {
      // Başlamış sohbette mevcut belgeler çıkarılamaz; yeni belge eklenir (karma cevap)
      if (activeConvIsAllDocs || activeConvDocIds.includes(doc.id)) return
      addDocsMutation.mutate({
        convId: conversationId,
        documentIds: [doc.id],
        docTitle: doc.title,
      })
      closeMenu()
      return
    }

    toggleDraftDoc(doc.id)
  }

  const submitDraft = () => {
    if (!canSend) return
    const text = draft.trim()
    const targetIds = mentionedDocs.map((d) => d.id)
    setDraft('')
    setMentionedDocs([])
    setMentionState(null)
    onSubmit({
      query: text,
      targetDocumentIds: targetIds.length > 0 ? targetIds : null,
    })
  }

  const filteredDocs = docSearch.trim()
    ? documents.filter((d) =>
        `${d.title} ${d.filename}`
          .toLowerCase()
          .includes(docSearch.trim().toLowerCase())
      )
    : documents

  const handleKeyDown = (e) => {
    if (showMentionMenu) {
      if (e.key === 'ArrowDown' && filteredMentionDocs.length > 0) {
        e.preventDefault()
        setMentionIndex((i) => (i + 1) % filteredMentionDocs.length)
        return
      }
      if (e.key === 'ArrowUp' && filteredMentionDocs.length > 0) {
        e.preventDefault()
        setMentionIndex(
          (i) =>
            (i - 1 + filteredMentionDocs.length) % filteredMentionDocs.length
        )
        return
      }
      if (
        (e.key === 'Enter' || e.key === 'Tab') &&
        filteredMentionDocs.length > 0
      ) {
        e.preventDefault()
        handleSelectMention(filteredMentionDocs[safeMentionIndex])
        return
      }
      if (e.key === 'Escape') {
        e.preventDefault()
        setMentionState(null)
        return
      }
    }

    if (
      e.key === 'Backspace' &&
      draft === '' &&
      mentionedDocs.length > 0
    ) {
      e.preventDefault()
      setMentionedDocs((prev) => prev.slice(0, -1))
      return
    }

    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submitDraft()
    }
  }

  const activeConvSingleDoc =
    activeConvDocIds.length === 1
      ? documents.find((d) => d.id === activeConvDocIds[0]) || null
      : null

  const placeholderText =
    mentionedDocs.length > 0
      ? `"@${mentionedDocs.map((d) => d.title).join(', @')}" için sorunu yaz…`
      : locked
        ? 'Başlamak için + ile belge ekle, @ ile belge seç veya dosyayı sürükleyip bırak…'
        : isExistingChat
          ? activeConvDocIds.length > 1
            ? 'Karma belgeler hakkında bir soru sor… (tek belge için @ yaz)'
            : activeConvSingleDoc
              ? `"${activeConvSingleDoc.title}" hakkında bir soru sor…`
              : 'Tüm belgeler hakkında bir soru sor… (tek belge için @ yaz)'
          : draftDocs.length === 1
            ? `"${draftDocs[0].title}" hakkında bir soru sor…`
            : draftDocs.length > 1
              ? `${draftDocs.length} belge hakkında karma bir soru sor…`
              : 'Tüm belgeler hakkında bir soru sor…'

  return (
    <div
      className={
        centered
          ? 'w-full'
          : 'sticky bottom-0 z-20 bg-gradient-to-t from-bg via-bg/95 to-transparent px-7 pb-5 pt-4 shrink-0'
      }
    >
      <form
        onSubmit={(e) => {
          e.preventDefault()
          submitDraft()
        }}
        className="relative w-full max-w-3xl mx-auto rounded-2xl bg-surface border border-border px-4 pt-3 pb-2.5 shadow-[0_2px_14px_rgba(27,27,24,0.045)] focus-within:border-border-hover transition-colors"
      >
        {/* @ Belge yönlendirme açılır menüsü (her zaman yukarı açılır, alttan kesilmez) */}
        {showMentionMenu && (
          <div
            ref={mentionContainerRef}
            className="absolute left-3 right-3 sm:right-auto sm:w-80 bottom-full mb-2 z-40 rounded-2xl bg-paper border border-border p-1.5 shadow-[0_14px_38px_rgba(30,28,24,0.14)] animate-[fadeIn_100ms_ease-out]"
          >
            <div className="px-2.5 py-1.5 flex items-center justify-between border-b border-border/70 mb-1">
              <span className="inline-flex items-center gap-1.5 text-[11.5px] font-medium text-ink">
                <AtSign className="size-3.5 text-accent" />
                <span>
                  {isExistingChat && !activeConvIsAllDocs
                    ? 'Sohbetteki belgeye yönlendir'
                    : 'Soruyu belgeye yönlendir'}
                </span>
              </span>
              <span className="text-[10.5px] font-mono text-muted">
                ↑↓ · Enter
              </span>
            </div>

            <div className="max-h-52 overflow-y-auto space-y-0.5">
              {filteredMentionDocs.length === 0 ? (
                <p className="px-2.5 py-2.5 text-[12px] text-muted text-center">
                  Eşleşen belge bulunamadı.
                </p>
              ) : (
                filteredMentionDocs.map((doc, idx) => {
                  const isActiveRow = idx === safeMentionIndex
                  const alreadyMentioned = mentionedDocs.some(
                    (m) => m.id === doc.id
                  )

                  return (
                    <button
                      key={doc.id}
                      type="button"
                      onMouseDown={(e) => {
                        e.preventDefault()
                        handleSelectMention(doc)
                      }}
                      onMouseEnter={() => setMentionIndex(idx)}
                      className={`w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-xl text-left text-[12.5px] transition-colors cursor-pointer ${
                        isActiveRow
                          ? 'bg-accent-soft text-accent-ink font-medium'
                          : 'text-ink-soft hover:bg-sidebar/80'
                      }`}
                    >
                      <span className="flex items-center gap-2 min-w-0">
                        <FileText className="size-3.5 shrink-0 opacity-75" />
                        <span className="truncate" title={doc.title}>
                          {doc.title}
                        </span>
                      </span>

                      {alreadyMentioned && (
                        <Check className="size-3.5 shrink-0 text-accent" />
                      )}
                    </button>
                  )
                })
              )}
            </div>
          </div>
        )}

        {/* 1) Yalnızca henüz başlamamış yeni sohbette (/) sabit boyutlu kompakt belge kartları */}
        {!isExistingChat && (draftAllDocs || draftDocs.length > 0) && (
          <div className="mb-2.5 flex items-stretch gap-2 overflow-x-auto pb-0.5">
            {draftAllDocs ? (
              <div className="relative w-36 shrink-0 rounded-xl bg-accent-soft/80 border border-accent/25 p-2.5 flex flex-col justify-between gap-2 text-accent-ink">
                <div className="flex items-center justify-between gap-1">
                  <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-paper/85 border border-accent/15 text-[10px] font-mono font-medium text-accent">
                    <Layers className="size-3 shrink-0" />
                    <span>TÜMÜ</span>
                  </span>
                  <button
                    type="button"
                    onClick={clearDraftScope}
                    disabled={disabled}
                    title="Seçimi kaldır"
                    aria-label="Seçimi kaldır"
                    className="p-0.5 rounded-md text-accent-ink/70 hover:text-accent-ink hover:bg-accent/15 transition-colors cursor-pointer disabled:opacity-40"
                  >
                    <X className="size-3.5" />
                  </button>
                </div>
                <p className="text-[12px] font-medium leading-snug line-clamp-2">
                  Tüm belgeler ({documents.length})
                </p>
              </div>
            ) : (
              draftDocs.map((doc) => {
                const ext = getDocExtBadge(doc.filename)
                return (
                  <div
                    key={doc.id}
                    className="relative w-36 shrink-0 rounded-xl bg-sidebar/75 hover:bg-accent-soft/55 border border-border hover:border-accent/30 p-2.5 flex flex-col justify-between gap-2 transition-colors"
                  >
                    <div className="flex items-center justify-between gap-1">
                      <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-paper border border-border/80 text-[10px] font-mono font-medium text-accent">
                        <FileText className="size-3 shrink-0" />
                        <span>{ext}</span>
                      </span>
                      <button
                        type="button"
                        onClick={() => removeDraftDoc(doc.id)}
                        disabled={disabled}
                        title="Belge seçimini kaldır"
                        aria-label={`${doc.title} seçimini kaldır`}
                        className="p-0.5 rounded-md text-muted hover:text-ink hover:bg-border/70 transition-colors cursor-pointer disabled:opacity-40"
                      >
                        <X className="size-3.5" />
                      </button>
                    </div>

                    <button
                      type="button"
                      onClick={() => previewDoc(doc.id)}
                      title={`${doc.title} (önizlemek için tıkla)`}
                      className="text-left text-[12px] font-medium text-ink leading-snug line-clamp-2 hover:text-accent-ink transition-colors cursor-pointer"
                    >
                      {doc.title}
                    </button>
                  </div>
                )
              })
            )}
          </div>
        )}

        {/* 2) @ ile yalnızca bu soruya özel hedef belge(ler) */}
        {mentionedDocs.length > 0 && (
          <div className="mb-2 flex items-center gap-1.5 flex-wrap">
            <span className="text-[11px] font-medium text-muted mr-0.5">
              Hedef:
            </span>
            {mentionedDocs.map((doc) => (
              <span
                key={doc.id}
                className="inline-flex items-center gap-1 max-w-full rounded-lg bg-accent text-on-accent pl-2 pr-1.5 py-0.5 text-[11.5px] font-medium"
              >
                <AtSign className="size-3 shrink-0 opacity-85" />
                <span className="truncate max-w-[220px]">{doc.title}</span>
                <button
                  type="button"
                  onClick={() => removeMentionedDoc(doc.id)}
                  disabled={disabled}
                  title="Hedef belgeyi kaldır"
                  aria-label={`${doc.title} hedefini kaldır`}
                  className="p-0.5 rounded hover:bg-white/15 transition-colors cursor-pointer"
                >
                  <X className="size-3" />
                </button>
              </span>
            ))}
          </div>
        )}

        <textarea
          ref={textareaRef}
          rows={2}
          value={draft}
          onChange={handleTextareaChange}
          onKeyDown={handleKeyDown}
          disabled={disabled}
          placeholder={placeholderText}
          className="w-full resize-none overflow-y-auto bg-transparent text-[14.5px] leading-relaxed text-ink outline-none placeholder:text-muted/80 disabled:opacity-60"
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
                    setMentionState(null)
                    setMenuView('root')
                    setMenuOpen(true)
                  }
                }}
                disabled={disabled || uploading}
                title={
                  isExistingChat
                    ? 'Sohbete yeni belge ekle (karma cevap)'
                    : 'Belge ekle'
                }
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
                <div className="absolute left-0 bottom-full mb-2 z-40 w-72 rounded-2xl bg-paper border border-border shadow-[0_12px_36px_rgba(30,28,24,0.12)] overflow-hidden animate-[fadeIn_120ms_ease-out]">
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
                          <p className="font-medium leading-tight">
                            Dosya yükle
                          </p>
                          <p className="text-[11px] text-muted mt-0.5">
                            {isExistingChat
                              ? 'Yeni .pdf / .docx yükle ve sohbete ekle'
                              : 'Bilgisayardan .pdf veya .docx'}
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
                          <p className="font-medium leading-tight">
                            {isExistingChat
                              ? 'Sohbete belge ekle'
                              : 'Belgelerimden ekle'}
                          </p>
                          <p className="text-[11px] text-muted mt-0.5">
                            {documents.length > 0
                              ? isExistingChat
                                ? 'Karma cevap için yeni belge dahil et'
                                : `${documents.length} kayıtlı belgeden seç`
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
                          {isExistingChat
                            ? 'Sohbete belge ekle'
                            : 'Belgelerimden seç'}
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

                      <div className="max-h-[min(14rem,42vh)] overflow-y-auto overscroll-contain space-y-0.5 pr-0.5">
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
                            {!isExistingChat && !docSearch.trim() && (
                              <button
                                type="button"
                                onClick={() => {
                                  setDraftAllDocs()
                                  closeMenu()
                                }}
                                className={`w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-[12.5px] text-left transition-colors cursor-pointer ${
                                  draftAllDocs
                                    ? 'bg-accent-soft text-accent-ink font-medium'
                                    : 'text-ink-soft hover:bg-sidebar/80'
                                }`}
                              >
                                <span className="flex items-center gap-2 truncate">
                                  <Layers className="size-3.5 shrink-0 opacity-75" />
                                  <span>Tüm belgeler ({documents.length})</span>
                                </span>
                                {draftAllDocs && (
                                  <Check className="size-3.5 text-accent shrink-0" />
                                )}
                              </button>
                            )}

                            {filteredDocs.map((doc) => {
                              const isLockedInConv =
                                isExistingChat &&
                                (activeConvIsAllDocs ||
                                  activeConvDocIds.includes(doc.id))
                              const isDraftSelected =
                                !isExistingChat &&
                                !draftAllDocs &&
                                draftDocIds.includes(doc.id)

                              return (
                                <button
                                  key={doc.id}
                                  type="button"
                                  disabled={
                                    isLockedInConv || addDocsMutation.isPending
                                  }
                                  onClick={() => handleLibraryDocClick(doc)}
                                  className={`w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-[12.5px] text-left transition-colors ${
                                    isLockedInConv
                                      ? 'bg-accent-soft/65 text-accent-ink/85 cursor-default'
                                      : isDraftSelected
                                        ? 'bg-accent-soft text-accent-ink font-medium cursor-pointer'
                                        : 'text-ink-soft hover:bg-sidebar/80 cursor-pointer'
                                  }`}
                                >
                                  <span className="flex items-center gap-2 min-w-0">
                                    <FileText className="size-3.5 shrink-0 opacity-70" />
                                    <span className="truncate" title={doc.title}>
                                      {doc.title}
                                    </span>
                                  </span>

                                  {isLockedInConv ? (
                                    <span className="inline-flex items-center gap-1 text-[10.5px] font-medium text-accent shrink-0">
                                      <Check className="size-3" />
                                      <span>Dahil</span>
                                    </span>
                                  ) : isDraftSelected ? (
                                    <Check className="size-3.5 text-accent shrink-0" />
                                  ) : isExistingChat ? (
                                    <Plus className="size-3.5 text-muted shrink-0" />
                                  ) : null}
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
              onChange={(e) => setSearchMode(e.target.value)}
              disabled={disabled}
              aria-label="Arama modu"
              className="text-[12px] px-2 py-1 rounded-md bg-transparent text-ink-soft hover:bg-sidebar outline-none cursor-pointer transition-colors disabled:opacity-50"
            >
              <option value="hybrid">Hibrit arama</option>
              <option value="vector">Vektör arama</option>
            </select>

            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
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

          <div className="flex items-center gap-1.5 shrink-0">
            {voice.isRecording ? (
              <div className="inline-flex items-center gap-2 pl-2.5 pr-1 py-1 rounded-full bg-danger-soft border border-danger/25 text-danger">
                <div
                  className="flex items-center gap-[2.5px] h-4"
                  aria-hidden="true"
                >
                  {voice.bars.map((val, idx) => (
                    <span
                      key={idx}
                      style={{ height: `${Math.max(3, Math.round(val * 16))}px` }}
                      className="w-[2.5px] rounded-full bg-danger/85 transition-[height] duration-75 ease-out"
                    />
                  ))}
                </div>
                <span className="text-[11.5px] font-mono tabular-nums min-w-8">
                  {formatRecTime(voice.elapsedSec)}
                </span>
                <button
                  type="button"
                  onClick={voice.cancelRecording}
                  title="Kaydı iptal et"
                  aria-label="Kaydı iptal et"
                  className="size-6 rounded-full flex items-center justify-center text-danger/75 hover:text-danger hover:bg-danger/10 transition-colors cursor-pointer"
                >
                  <X className="size-3.5" />
                </button>
                <button
                  type="button"
                  onClick={voice.stopRecording}
                  title="Kaydı durdur ve metne çevir"
                  aria-label="Kaydı durdur ve metne çevir"
                  className="size-6 rounded-full flex items-center justify-center bg-danger text-on-accent hover:bg-danger/90 transition-colors cursor-pointer"
                >
                  <Square className="size-2.5 fill-current" />
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={voice.startRecording}
                disabled={disabled || locked || voice.isTranscribing}
                title={
                  voice.isTranscribing
                    ? 'Ses metne çevriliyor...'
                    : locked
                      ? 'Sesli soru sormak için önce bir belge seç'
                      : 'Sesli yazdır (Dikte)'
                }
                aria-label="Sesli yazdır"
                className={`size-8 rounded-full flex items-center justify-center shrink-0 transition-colors ${
                  voice.isTranscribing
                    ? 'bg-accent-soft text-accent cursor-wait'
                    : disabled || locked
                      ? 'text-muted/45 cursor-not-allowed'
                      : 'text-ink-soft hover:text-ink hover:bg-sidebar cursor-pointer'
                }`}
              >
                {voice.isTranscribing ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : (
                  <Mic className="size-4" />
                )}
              </button>
            )}

            <button
              type="submit"
              disabled={!canSend || voice.isRecording || voice.isTranscribing}
              title={
                locked
                  ? 'Önce + ile bir belge seç, @ ile belge etiketle veya dosya yükle'
                  : 'Gönder'
              }
              aria-label="Gönder"
              className={`size-8 rounded-full flex items-center justify-center shrink-0 transition-colors ${
                canSend && !voice.isRecording && !voice.isTranscribing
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
        </div>
      </form>
    </div>
  )
}
