import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  AlertCircle,
  Eye,
  FilePlus2,
  FileText,
  Layers,
  Loader2,
  LogOut,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Pencil,
  Plus,
  SquarePen,
  Trash2,
  X,
} from 'lucide-react'
import { useLogout, useMe } from '../hooks/useAuth.js'
import {
  getConversationDocIds,
  useConversations,
  useDeleteConversation,
  usePrefetchConversationMessages,
  useUpdateConversation,
} from '../hooks/useConversations.js'
import {
  useDeleteDocument,
  useDocuments,
  useRenameDocument,
} from '../hooks/useDocuments.js'
import { useUiStore } from '../stores/useUiStore.js'

function getInitials(name = '', email = '') {
  const clean = name.trim()
  if (clean) {
    const parts = clean.split(/\s+/)
    if (parts.length >= 2) {
      return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
    }
    return clean.slice(0, 2).toUpperCase()
  }
  return (email[0] || '?').toUpperCase()
}

export default function Sidebar({ onPickFile }) {
  const { conversationId: activeConversationId } = useParams()
  const navigate = useNavigate()

  const { data: user } = useMe()
  const logoutMutation = useLogout()
  const { data: documents = [] } = useDocuments()
  const { data: conversations = [] } = useConversations()

  const prefetchMessages = usePrefetchConversationMessages()
  const updateConversationMutation = useUpdateConversation()
  const deleteConversationMutation = useDeleteConversation()
  const renameDocumentMutation = useRenameDocument()
  const deleteDocumentMutation = useDeleteDocument()

  const collapsed = useUiStore((s) => s.sidebarCollapsed)
  const toggleSidebar = useUiStore((s) => s.toggleSidebar)
  const highlightedDocId = useUiStore((s) => s.highlightedDocId)
  const toggleHighlightedDoc = useUiStore((s) => s.toggleHighlightedDoc)
  const clearHighlightedDoc = useUiStore((s) => s.clearHighlightedDoc)
  const previewDoc = useUiStore((s) => s.previewDoc)
  const prepareNewChat = useUiStore((s) => s.prepareNewChat)
  const openConfirm = useUiStore((s) => s.openConfirm)
  const uploading = useUiStore((s) => Boolean(s.uploadingFileName))
  const pendingAsks = useUiStore((s) => s.pendingAsks)
  const failedAsks = useUiStore((s) => s.failedAsks)

  const [editingKey, setEditingKey] = useState(null)
  const [editingTitle, setEditingTitle] = useState('')
  const [contextMenu, setContextMenu] = useState(null) // { x, y, type: 'doc' | 'all', doc? }

  const initials = getInitials(user?.full_name, user?.email)
  const deletingConvId = deleteConversationMutation.isPending
    ? deleteConversationMutation.variables
    : null
  const deletingDocId = deleteDocumentMutation.isPending
    ? deleteDocumentMutation.variables
    : null

  const activeConversation = activeConversationId
    ? conversations.find((c) => c.id === activeConversationId) || null
    : null
  const activeConvDocIds = getConversationDocIds(activeConversation)

  const highlightedDoc = highlightedDocId
    ? documents.find((d) => d.id === highlightedDocId) || null
    : null

  const matchedConvCount = highlightedDocId
    ? conversations.filter((c) =>
        getConversationDocIds(c).includes(highlightedDocId)
      ).length
    : 0

  useEffect(() => {
    if (!contextMenu) return

    const close = () => setContextMenu(null)
    const handleKey = (e) => {
      if (e.key === 'Escape') close()
    }

    window.addEventListener('click', close)
    window.addEventListener('scroll', close, true)
    window.addEventListener('keydown', handleKey)
    return () => {
      window.removeEventListener('click', close)
      window.removeEventListener('scroll', close, true)
      window.removeEventListener('keydown', handleKey)
    }
  }, [contextMenu])

  const openContextMenu = (e, payload) => {
    e.preventDefault()
    e.stopPropagation()
    const menuWidth = 216
    const menuHeight = payload.type === 'all' ? 56 : 168
    const x = Math.min(e.clientX, window.innerWidth - menuWidth - 8)
    const y = Math.min(e.clientY, window.innerHeight - menuHeight - 8)
    setContextMenu({ x: Math.max(8, x), y: Math.max(8, y), ...payload })
  }

  const handleNewChat = () => {
    prepareNewChat(null)
    navigate('/', { state: { presetDocId: null } })
  }

  const handleStartChatWithDoc = (docId) => {
    prepareNewChat(docId)
    navigate('/', { state: { presetDocId: docId } })
  }

  const handleLogout = () => {
    logoutMutation.mutate()
  }

  const startEdit = (e, key, currentTitle) => {
    e?.stopPropagation()
    setEditingKey(key)
    setEditingTitle(currentTitle)
  }

  const cancelEdit = () => {
    setEditingKey(null)
    setEditingTitle('')
  }

  const commitDocEdit = (doc) => {
    const clean = editingTitle.trim()
    cancelEdit()
    if (!clean || clean === doc.title) return
    renameDocumentMutation.mutate({ docId: doc.id, title: clean })
  }

  const commitConvEdit = (conv) => {
    const clean = editingTitle.trim()
    cancelEdit()
    if (!clean || clean === conv.title) return
    updateConversationMutation.mutate({
      convId: conv.id,
      payload: { title: clean },
    })
  }

  const requestDeleteConv = (conv) => {
    if (pendingAsks[conv.id]) return
    openConfirm({
      title: 'Sohbeti sil',
      message: `"${conv.title}" sohbeti ve içindeki tüm mesajlar kalıcı olarak silinecek.`,
      confirmLabel: 'Sohbeti sil',
      tone: 'danger',
      onConfirm: async () => {
        await deleteConversationMutation.mutateAsync(conv.id)
        if (activeConversationId === conv.id) {
          navigate('/', { replace: true })
        }
      },
    })
  }

  const requestDeleteDoc = (doc) => {
    openConfirm({
      title: 'Belgeyi sil',
      message: `"${doc.title}" belgesi ve indekslenmiş tüm parçaları kalıcı olarak silinecek.`,
      confirmLabel: 'Belgeyi sil',
      tone: 'danger',
      onConfirm: async () => {
        await deleteDocumentMutation.mutateAsync(doc.id)
      },
    })
  }

  if (collapsed) {
    return (
      <aside className="w-[60px] shrink-0 flex flex-col items-center justify-between py-4 px-2 bg-sidebar border-r border-border transition-[width] duration-200 ease-out">
        {/* Üst mini ikon şeridi */}
        <div className="flex flex-col items-center gap-2">
          <button
            type="button"
            onClick={toggleSidebar}
            title="Sol paneli genişlet"
            aria-label="Sol paneli genişlet"
            className="size-9 rounded-xl flex items-center justify-center text-ink-soft hover:bg-border/70 hover:text-ink transition-colors cursor-pointer"
          >
            <PanelLeftOpen className="size-[18px]" />
          </button>

          <button
            type="button"
            onClick={handleNewChat}
            title="Yeni sohbet"
            aria-label="Yeni sohbet"
            className="size-9 rounded-xl flex items-center justify-center bg-surface border border-border text-accent hover:bg-paper hover:border-border-hover transition-colors cursor-pointer mt-1"
          >
            <SquarePen className="size-4" />
          </button>

          <div className="w-6 h-px bg-border my-1.5" />

          <button
            type="button"
            onClick={toggleSidebar}
            title={`Sohbetler (${conversations.length})`}
            aria-label="Sohbetleri göster"
            className="size-9 rounded-xl flex items-center justify-center text-ink-soft hover:bg-border/60 hover:text-ink transition-colors cursor-pointer"
          >
            <MessageSquare className="size-[17px]" />
          </button>

          <button
            type="button"
            onClick={toggleSidebar}
            title={`Belgeler (${documents.length})`}
            aria-label="Belgeleri göster"
            className="size-9 rounded-xl flex items-center justify-center text-ink-soft hover:bg-border/60 hover:text-ink transition-colors cursor-pointer"
          >
            <Layers className="size-[17px]" />
          </button>

          <button
            type="button"
            onClick={onPickFile}
            disabled={uploading}
            title="Belge yükle (.pdf / .docx)"
            aria-label="Belge yükle"
            className="size-9 rounded-xl flex items-center justify-center text-ink-soft hover:bg-border/60 hover:text-accent transition-colors cursor-pointer disabled:opacity-40"
          >
            <FilePlus2 className="size-[17px]" />
          </button>
        </div>

        {/* Alt profil & çıkış */}
        {user && (
          <div className="flex flex-col items-center gap-2">
            <button
              type="button"
              onClick={handleLogout}
              title="Çıkış yap"
              aria-label="Çıkış yap"
              className="size-8 rounded-lg flex items-center justify-center text-muted hover:text-danger hover:bg-danger-soft/70 transition-colors cursor-pointer"
            >
              <LogOut className="size-4" />
            </button>

            <button
              type="button"
              onClick={toggleSidebar}
              title={`${user.full_name} (${user.email})`}
              aria-label="Profil bilgisi"
              className="size-8 rounded-full bg-accent text-on-accent text-[11.5px] font-medium flex items-center justify-center tracking-tight cursor-pointer hover:bg-accent-hover transition-colors"
            >
              {initials}
            </button>
          </div>
        )}
      </aside>
    )
  }

  return (
    <aside className="w-64 shrink-0 flex flex-col px-3.5 py-5 bg-sidebar border-r border-border transition-[width] duration-200 ease-out">
      {/* Marka + daraltma */}
      <div className="px-2 mb-4 flex items-center justify-between gap-2">
        <h1 className="font-display text-[22px] leading-none font-normal tracking-tight text-accent">
          docrag
        </h1>
        <button
          type="button"
          onClick={toggleSidebar}
          title="Sol paneli daralt"
          aria-label="Sol paneli daralt"
          className="p-1.5 rounded-lg text-ink-soft hover:bg-border/70 transition-colors cursor-pointer"
        >
          <PanelLeftClose className="size-4 opacity-75" />
        </button>
      </div>

      {/* Yeni sohbet butonu */}
      <button
        type="button"
        onClick={handleNewChat}
        className="w-full mb-5 flex items-center gap-2 px-3 py-2 rounded-xl border border-border bg-surface hover:bg-paper hover:border-border-hover text-[13px] font-medium text-ink transition-colors cursor-pointer"
      >
        <SquarePen className="size-3.5 text-accent shrink-0" />
        <span>Yeni sohbet</span>
      </button>

      {/* Kaydırılabilir alan: Sohbetler + Belgeler */}
      <div className="flex-1 overflow-y-auto space-y-5 min-h-0">
        {/* Bölüm 1: Sohbetler */}
        <div className="space-y-0.5">
          <div className="px-2.5 mb-1.5 flex items-center justify-between">
            <p className="text-[11px] font-medium tracking-wide text-muted">
              Sohbetler
            </p>
            <span className="text-[11px] tabular-nums text-muted font-mono">
              {highlightedDocId
                ? `${matchedConvCount}/${conversations.length}`
                : conversations.length}
            </span>
          </div>

          {highlightedDoc && (
            <div className="mx-1 mb-2 flex items-center justify-between gap-1.5 rounded-lg bg-accent-soft/85 border border-accent/25 px-2.5 py-1.5 text-[11.5px] text-accent-ink">
              <span className="flex items-center gap-1.5 min-w-0">
                <FileText className="size-3 shrink-0 opacity-80" />
                <span className="truncate font-medium" title={highlightedDoc.title}>
                  {highlightedDoc.title}
                </span>
              </span>
              <button
                type="button"
                onClick={clearHighlightedDoc}
                title="Vurguyu temizle"
                aria-label="Belge vurgusunu temizle"
                className="p-0.5 rounded hover:bg-accent/15 cursor-pointer shrink-0"
              >
                <X className="size-3" />
              </button>
            </div>
          )}

          {conversations.length === 0 && (
            <p className="px-2.5 py-2 text-[12px] text-muted leading-relaxed">
              Henüz sohbet yok. İlk sorunuzla otomatik oluşur.
            </p>
          )}

          {highlightedDoc && matchedConvCount === 0 && conversations.length > 0 && (
            <div className="mx-1 mb-1.5 rounded-lg bg-surface/80 border border-border px-2.5 py-2 text-[11.5px] text-muted space-y-1.5">
              <p>Bu belgeyle bağlantılı sohbet yok.</p>
              <button
                type="button"
                onClick={() => handleStartChatWithDoc(highlightedDoc.id)}
                className="inline-flex items-center gap-1 text-accent font-medium hover:underline cursor-pointer"
              >
                <SquarePen className="size-3" />
                <span>Bu belgeyle yeni sohbet aç</span>
              </button>
            </div>
          )}

          {conversations.map((conv) => {
            const active = activeConversationId === conv.id
            const isDeleting = deletingConvId === conv.id
            const isEditing = editingKey === `conv:${conv.id}`
            const isGenerating = Boolean(pendingAsks[conv.id])
            const hasFailed = Boolean(failedAsks[conv.id])
            const convDocIds = getConversationDocIds(conv)
            const isLinkedToHighlight = Boolean(
              highlightedDocId && convDocIds.includes(highlightedDocId)
            )
            const isDimmed = Boolean(highlightedDocId && !isLinkedToHighlight)

            return (
              <div
                key={conv.id}
                onMouseDown={() => {
                  if (!isEditing && !active) prefetchMessages(conv.id)
                }}
                onClick={() => {
                  if (!isEditing && !active) navigate(`/c/${conv.id}`)
                }}
                className={`group flex items-center justify-between gap-1.5 px-2.5 py-2 rounded-lg text-[13px] transition-all cursor-pointer ${
                  isLinkedToHighlight
                    ? active
                      ? 'bg-sidebar-active text-accent-ink font-medium border-l-2 border-accent pl-2 shadow-[0_1px_6px_rgba(27,77,62,0.10)]'
                      : 'bg-accent-soft/80 text-accent-ink font-medium border-l-2 border-accent pl-2 hover:bg-accent-soft'
                    : active
                      ? 'bg-sidebar-active text-accent-ink font-medium'
                      : 'text-ink-soft hover:bg-border/45'
                } ${isDimmed ? 'opacity-40 hover:opacity-85' : ''} ${
                  isDeleting ? 'opacity-50 pointer-events-none' : ''
                }`}
              >
                <span className="flex items-center gap-2 min-w-0 flex-1">
                  {isGenerating ? (
                    <span
                      title="Yanıt üretiliyor…"
                      className="inline-flex shrink-0"
                    >
                      <Loader2 className="size-3.5 animate-spin text-accent" />
                    </span>
                  ) : hasFailed ? (
                    <span
                      title="Yanıt alınamadı — tekrar denenebilir"
                      className="inline-flex shrink-0"
                    >
                      <AlertCircle className="size-3.5 text-[#a56312]" />
                    </span>
                  ) : (
                    <MessageSquare
                      className={`size-3.5 shrink-0 ${
                        isLinkedToHighlight ? 'text-accent opacity-95' : 'opacity-65'
                      }`}
                    />
                  )}

                  {isEditing ? (
                    <input
                      autoFocus
                      type="text"
                      value={editingTitle}
                      onClick={(e) => e.stopPropagation()}
                      onMouseDown={(e) => e.stopPropagation()}
                      onChange={(e) => setEditingTitle(e.target.value)}
                      onBlur={() => commitConvEdit(conv)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault()
                          commitConvEdit(conv)
                        } else if (e.key === 'Escape') {
                          cancelEdit()
                        }
                      }}
                      className="w-full min-w-0 rounded bg-paper px-1.5 py-0.5 text-[12.5px] font-normal text-ink border border-accent/50 outline-none"
                    />
                  ) : (
                    <span className="truncate" title={conv.title}>
                      {conv.title}
                    </span>
                  )}
                </span>

                {!isEditing && (
                  <span className="flex items-center gap-0.5 shrink-0 opacity-0 group-hover:opacity-100 transition-opacity">
                    <button
                      type="button"
                      onMouseDown={(e) => e.stopPropagation()}
                      onClick={(e) =>
                        startEdit(e, `conv:${conv.id}`, conv.title)
                      }
                      title="Sohbeti yeniden adlandır"
                      aria-label={`${conv.title} sohbetini yeniden adlandır`}
                      className="p-0.5 rounded text-muted hover:text-accent cursor-pointer"
                    >
                      <Pencil className="size-3" />
                    </button>
                    <button
                      type="button"
                      disabled={isGenerating}
                      onMouseDown={(e) => e.stopPropagation()}
                      onClick={(e) => {
                        e.stopPropagation()
                        requestDeleteConv(conv)
                      }}
                      title={
                        isGenerating
                          ? 'Yanıt üretilirken sohbet silinemez'
                          : 'Sohbeti sil'
                      }
                      aria-label={`${conv.title} sohbetini sil`}
                      className={`p-0.5 rounded transition-colors ${
                        isGenerating
                          ? 'text-muted/40 cursor-not-allowed'
                          : 'text-muted hover:text-danger cursor-pointer'
                      }`}
                    >
                      <Trash2 className="size-3.5" />
                    </button>
                  </span>
                )}
              </div>
            )
          })}
        </div>

        {/* Bölüm 2: Belgeler */}
        <div className="space-y-0.5">
          <div className="px-2.5 mb-1.5 flex items-center justify-between">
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
            onClick={clearHighlightedDoc}
            onContextMenu={(e) =>
              documents.length > 0 && openContextMenu(e, { type: 'all' })
            }
            title="Tüm sohbetleri normal göster (sağ tık: tüm belgelerle yeni sohbet)"
            className={`w-full flex items-center justify-between px-2.5 py-2 rounded-lg text-[13px] text-left transition-colors cursor-pointer ${
              highlightedDocId === null
                ? 'text-ink-soft hover:bg-border/45'
                : 'text-muted hover:text-ink hover:bg-border/45'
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
            <p className="px-2.5 py-3 text-[12px] text-muted leading-relaxed">
              Henüz belge yok. + butonundan veya sürükleyerek yükleyebilirsin.
            </p>
          )}

          {documents.map((doc) => {
            const isHighlighted = highlightedDocId === doc.id
            const inActiveConv = activeConvDocIds.includes(doc.id)
            const isDeleting = deletingDocId === doc.id
            const isEditing = editingKey === `doc:${doc.id}`
            const linkedCount = conversations.filter((c) =>
              getConversationDocIds(c).includes(doc.id)
            ).length

            return (
              <div
                key={doc.id}
                onClick={() => {
                  if (!isEditing) toggleHighlightedDoc(doc.id)
                }}
                onContextMenu={(e) => openContextMenu(e, { type: 'doc', doc })}
                className={`group flex items-center justify-between gap-1.5 px-2.5 py-2 rounded-lg text-[13px] transition-colors cursor-pointer ${
                  isHighlighted
                    ? 'bg-sidebar-active text-accent-ink font-medium ring-1 ring-accent/25'
                    : 'text-ink-soft hover:bg-border/45'
                } ${isDeleting ? 'opacity-50 pointer-events-none' : ''}`}
              >
                <span className="flex items-center gap-2 min-w-0 flex-1">
                  <span className="relative inline-flex shrink-0">
                    <FileText
                      className={`size-3.5 ${
                        isHighlighted ? 'text-accent' : 'opacity-70'
                      }`}
                    />
                    {inActiveConv && (
                      <span
                        title="Aktif sohbete dahil"
                        className="absolute -right-0.5 -top-0.5 size-1.5 rounded-full bg-accent"
                      />
                    )}
                  </span>

                  {isEditing ? (
                    <input
                      autoFocus
                      type="text"
                      value={editingTitle}
                      onClick={(e) => e.stopPropagation()}
                      onChange={(e) => setEditingTitle(e.target.value)}
                      onBlur={() => commitDocEdit(doc)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault()
                          commitDocEdit(doc)
                        } else if (e.key === 'Escape') {
                          cancelEdit()
                        }
                      }}
                      className="w-full min-w-0 rounded bg-paper px-1.5 py-0.5 text-[12.5px] font-normal text-ink border border-accent/50 outline-none"
                    />
                  ) : (
                    <span
                      className="truncate"
                      title={`${doc.title} (tıkla: bağlı sohbetleri vurgula · sağ tık: seçenekler)`}
                    >
                      {doc.title}
                    </span>
                  )}
                </span>

                {!isEditing && (
                  <span className="flex items-center gap-1 shrink-0">
                    {linkedCount > 0 && (
                      <span
                        className={`text-[10.5px] font-mono tabular-nums px-1.5 py-0.2 rounded group-hover:hidden ${
                          isHighlighted
                            ? 'bg-accent text-on-accent'
                            : 'text-muted'
                        }`}
                      >
                        {linkedCount}
                      </span>
                    )}

                    <span className="hidden group-hover:flex items-center gap-0.5">
                      <button
                        type="button"
                        onClick={(e) =>
                          startEdit(e, `doc:${doc.id}`, doc.title)
                        }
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
                          requestDeleteDoc(doc)
                        }}
                        title="Belgeyi sil"
                        aria-label={`${doc.title} belgesini sil`}
                        className="p-0.5 rounded text-muted hover:text-danger cursor-pointer"
                      >
                        <Trash2 className="size-3.5" />
                      </button>
                    </span>
                  </span>
                )}
              </div>
            )
          })}
        </div>
      </div>

      {/* Alt alan: profil + çıkış */}
      {user && (
        <div className="pt-3 mt-3 border-t border-border px-1.5 flex items-center justify-between gap-2.5">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="size-8 rounded-full bg-accent text-on-accent text-[11.5px] font-medium flex items-center justify-center shrink-0 tracking-tight">
              {initials}
            </div>
            <div className="min-w-0">
              <p className="text-[12.5px] font-medium text-ink truncate">
                {user.full_name}
              </p>
              <p className="text-[11px] text-muted truncate">{user.email}</p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            title="Çıkış yap"
            aria-label="Çıkış yap"
            className="p-1.5 rounded-lg text-muted hover:text-danger hover:bg-danger-soft/70 transition-colors cursor-pointer shrink-0"
          >
            <LogOut className="size-3.5" />
          </button>
        </div>
      )}

      {/* Belge sağ tık bağlam menüsü */}
      {contextMenu && (
        <div
          style={{ left: `${contextMenu.x}px`, top: `${contextMenu.y}px` }}
          onClick={(e) => e.stopPropagation()}
          className="fixed z-50 w-54 rounded-xl bg-paper border border-border p-1.5 shadow-[0_12px_34px_rgba(30,28,24,0.14)] text-[13px] animate-[fadeIn_100ms_ease-out]"
        >
          {contextMenu.type === 'all' ? (
            <button
              type="button"
              onClick={() => {
                setContextMenu(null)
                handleStartChatWithDoc('all')
              }}
              className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-left text-ink hover:bg-sidebar/80 transition-colors cursor-pointer"
            >
              <SquarePen className="size-3.5 text-accent shrink-0" />
              <span>Tüm belgelerle yeni sohbet</span>
            </button>
          ) : (
            <div className="space-y-0.5">
              <button
                type="button"
                onClick={() => {
                  const target = contextMenu.doc
                  setContextMenu(null)
                  handleStartChatWithDoc(target.id)
                }}
                className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-left text-ink hover:bg-sidebar/80 transition-colors cursor-pointer"
              >
                <SquarePen className="size-3.5 text-accent shrink-0" />
                <span>Bu belgeyle yeni sohbet</span>
              </button>

              <button
                type="button"
                onClick={() => {
                  const target = contextMenu.doc
                  setContextMenu(null)
                  previewDoc(target.id)
                }}
                className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-left text-ink-soft hover:bg-sidebar/80 transition-colors cursor-pointer"
              >
                <Eye className="size-3.5 shrink-0 opacity-75" />
                <span>Belgeyi önizle</span>
              </button>

              <button
                type="button"
                onClick={() => {
                  const target = contextMenu.doc
                  setContextMenu(null)
                  startEdit(null, `doc:${target.id}`, target.title)
                }}
                className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-left text-ink-soft hover:bg-sidebar/80 transition-colors cursor-pointer"
              >
                <Pencil className="size-3.5 shrink-0 opacity-75" />
                <span>Yeniden adlandır</span>
              </button>

              <div className="my-1 h-px bg-border/80" />

              <button
                type="button"
                onClick={() => {
                  const target = contextMenu.doc
                  setContextMenu(null)
                  requestDeleteDoc(target)
                }}
                className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-left text-danger hover:bg-danger-soft/80 transition-colors cursor-pointer"
              >
                <Trash2 className="size-3.5 shrink-0" />
                <span>Belgeyi sil</span>
              </button>
            </div>
          )}
        </div>
      )}
    </aside>
  )
}
