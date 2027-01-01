import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import {
  ArrowLeft,
  FileText,
  FileType,
  FolderOpen,
  Loader2,
  MessageSquareOff,
  X,
} from 'lucide-react'
import {
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
  useParams,
} from 'react-router-dom'

import ChatHeader from './components/ChatHeader.jsx'
import Composer from './components/Composer.jsx'
import ConfirmModal from './components/ConfirmModal.jsx'
import MessageList from './components/MessageList.jsx'
import { GuestRoute, ProtectedRoute } from './components/RouteGuards.jsx'
import Sidebar from './components/Sidebar.jsx'
import {
  getConversationDocIds,
  useAskInConversation,
  useConversationMessages,
  useConversations,
} from './hooks/useConversations.js'
import { useDocuments, useUploadDocument } from './hooks/useDocuments.js'
import { useUiStore } from './stores/useUiStore.js'

const AuthPage = lazy(() => import('./components/AuthPage.jsx'))
const DocumentViewer = lazy(() => import('./components/DocumentViewer.jsx'))

function PageLoader() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-bg text-muted">
      <Loader2 className="size-5 animate-spin" />
    </div>
  )
}

function ViewerFallback({ width }) {
  return (
    <section
      style={{ width: `${width}%` }}
      className="shrink-0 min-w-70 flex items-center justify-center bg-viewer text-muted"
    >
      <Loader2 className="size-5 animate-spin text-accent/70" />
    </section>
  )
}

function Workspace() {
  const { conversationId } = useParams()
  const location = useLocation()
  const navigate = useNavigate()

  const { data: documents = [] } = useDocuments()
  const { data: conversations = [] } = useConversations()
  const {
    data: serverMessages = [],
    isPending: isMessagesPending,
    isError: isMessagesError,
    error: messagesError,
  } = useConversationMessages(conversationId)

  const uploadMutation = useUploadDocument()
  const { ask, retry } = useAskInConversation()

  const convKey = conversationId || '__new__'
  const draftDocIds = useUiStore((s) => s.draftDocIds)
  const draftAllDocs = useUiStore((s) => s.draftAllDocs)
  const viewerOpen = useUiStore((s) => s.viewerOpen)
  const viewerDocId = useUiStore((s) => s.viewerDocId)
  const viewerWidth = useUiStore((s) => s.viewerWidth)
  const setViewerWidth = useUiStore((s) => s.setViewerWidth)
  const activeSourceKey = useUiStore((s) => s.activeSourceKey)
  const notice = useUiStore((s) => s.notice)
  const clearNotice = useUiStore((s) => s.clearNotice)
  const uploadingFileName = useUiStore((s) => s.uploadingFileName)
  const searchMode = useUiStore((s) => s.searchMode)
  const provider = useUiStore((s) => s.provider)
  const pendingAsk = useUiStore((s) => s.pendingAsks[convKey] || null)
  const failedAsk = useUiStore((s) => s.failedAsks[convKey] || null)

  const [isResizingViewer, setIsResizingViewer] = useState(false)
  const [isDraggingFile, setIsDraggingFile] = useState(false)

  const workspaceRef = useRef(null)
  const dragDepthRef = useRef(0)
  const fileInputRef = useRef(null)
  const prevConvIdRef = useRef(conversationId)
  const syncedConvIdRef = useRef(null)

  const activeConversation = conversationId
    ? conversations.find((c) => c.id === conversationId) || null
    : null
  const activeConvDocIds = getConversationDocIds(activeConversation)
  const conversationDocs = activeConvDocIds
    .map((id) => documents.find((d) => d.id === id))
    .filter(Boolean)
  const isAllDocsScope = Boolean(
    conversationId && activeConversation && activeConvDocIds.length === 0
  )

  // Rota değişiminde viewer'ı kapat ve yeni sohbet ön-seçimini senkronla
  useEffect(() => {
    const prevId = prevConvIdRef.current
    prevConvIdRef.current = conversationId

    const ui = useUiStore.getState()

    if (!conversationId) {
      syncedConvIdRef.current = null
      if (location.state && 'presetDocId' in location.state) {
        ui.prepareNewChat(location.state.presetDocId)
      } else if (prevId) {
        ui.prepareNewChat(null)
      }
      return
    }

    if (location.state?.justCreatedConvId === conversationId) {
      syncedConvIdRef.current = conversationId
      return
    }

    if (prevId !== conversationId) {
      syncedConvIdRef.current = null
      ui.syncForConversationRoute(null)
    }
  }, [conversationId, location.key, location.state])

  useEffect(() => {
    if (!conversationId || !activeConversation) return
    if (syncedConvIdRef.current === conversationId) return

    syncedConvIdRef.current = conversationId
    const primaryDocId = getConversationDocIds(activeConversation)[0] ?? null
    useUiStore.getState().syncForConversationRoute(primaryDocId)
  }, [conversationId, activeConversation])

  // Kaynak paneli genişlik sürükleme dinleyicisi
  useEffect(() => {
    if (!isResizingViewer) return

    const handleMove = (e) => {
      const container = workspaceRef.current
      if (!container) return

      const rect = container.getBoundingClientRect()
      const pct = ((rect.right - e.clientX) / rect.width) * 100
      setViewerWidth(pct)
    }

    const handleUp = () => setIsResizingViewer(false)

    document.body.style.userSelect = 'none'
    document.body.style.cursor = 'col-resize'
    window.addEventListener('mousemove', handleMove)
    window.addEventListener('mouseup', handleUp)

    return () => {
      document.body.style.userSelect = ''
      document.body.style.cursor = ''
      window.removeEventListener('mousemove', handleMove)
      window.removeEventListener('mouseup', handleUp)
    }
  }, [isResizingViewer, setViewerWidth])

  const draftDocs = draftDocIds
    .map((id) => documents.find((d) => d.id === id))
    .filter(Boolean)

  const activeMessage = activeSourceKey
    ? serverMessages.find((m) => m.id === activeSourceKey.msgId) || null
    : null
  const activeHit =
    activeSourceKey && activeMessage
      ? activeMessage.sources?.[activeSourceKey.citeIndex - 1] ?? null
      : null

  const fallbackDoc = conversationDocs[0] || draftDocs[0] || null
  const viewerDoc =
    documents.find((d) => d.id === viewerDocId) || fallbackDoc || null
  const highlightedChunkIndex =
    activeHit && viewerDoc && activeHit.document_id === viewerDoc.id
      ? activeHit.chunk_index
      : null

  const isNotFoundConv =
    Boolean(conversationId) &&
    isMessagesError &&
    (messagesError?.status === 404 || messagesError?.status === 422)

  const loadingMessages =
    Boolean(conversationId) && isMessagesPending && !pendingAsk && !failedAsk

  const hasDraftScope = draftAllDocs || draftDocs.length > 0
  const isEmptyChat =
    !isNotFoundConv &&
    serverMessages.length === 0 &&
    !loadingMessages &&
    !pendingAsk &&
    !failedAsk &&
    !isMessagesError

  const headerTitle = isNotFoundConv
    ? ''
    : activeConversation
      ? activeConversation.title
      : draftDocs.length === 1
        ? draftDocs[0].title
        : draftDocs.length > 1
          ? `${draftDocs.length} belge · karma`
          : draftAllDocs
            ? 'Tüm belgeler'
            : ''

  useEffect(() => {
    document.title = headerTitle ? `${headerTitle} · docrag` : 'docrag'
  }, [headerTitle])

  const handlePickFile = () => {
    fileInputRef.current?.click()
  }

  const processFile = (file) => {
    if (!file || uploadMutation.isPending) return
    uploadMutation.mutate({ file, conversationId: conversationId || null })
  }

  const handleFileInputChange = (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (file) processFile(file)
  }

  const handleDragEnter = (e) => {
    if (!e.dataTransfer?.types?.includes('Files')) return
    e.preventDefault()
    dragDepthRef.current += 1
    setIsDraggingFile(true)
  }

  const handleDragOver = (e) => {
    if (!e.dataTransfer?.types?.includes('Files')) return
    e.preventDefault()
    e.dataTransfer.dropEffect = 'copy'
  }

  const handleDragLeave = (e) => {
    if (!e.dataTransfer?.types?.includes('Files')) return
    e.preventDefault()
    dragDepthRef.current = Math.max(0, dragDepthRef.current - 1)
    if (dragDepthRef.current === 0) {
      setIsDraggingFile(false)
    }
  }

  const handleDrop = (e) => {
    e.preventDefault()
    dragDepthRef.current = 0
    setIsDraggingFile(false)
    const dropped = e.dataTransfer?.files?.[0]
    if (dropped) processFile(dropped)
  }

  const handleAsk = ({ query, targetDocumentIds = null }) => {
    ask({
      conversationId: conversationId || null,
      query,
      documentIds: draftDocIds,
      allDocs: draftAllDocs,
      targetDocumentIds,
      searchMode,
      provider,
    })
  }

  const handleRetry = () => {
    retry(conversationId || null)
  }

  const generalFetchError =
    !isNotFoundConv && isMessagesError
      ? `Sohbet geçmişi yüklenemedi: ${messagesError?.message || 'Bilinmeyen hata'}`
      : null

  return (
    <div
      onDragEnter={handleDragEnter}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      className="relative h-screen flex overflow-hidden bg-bg text-ink"
    >
      <Sidebar onPickFile={handlePickFile} />

      <div ref={workspaceRef} className="flex-1 min-w-0 flex">
        <main className="flex-1 min-w-0 h-full overflow-y-auto flex flex-col">
          <ChatHeader
            title={headerTitle}
            showViewerButton={(!isEmptyChat && !isNotFoundConv) || viewerOpen}
            conversationDocs={conversationId ? conversationDocs : []}
            isAllDocsScope={isAllDocsScope}
          />

          {(uploadingFileName || notice) && (
            <div className="sticky top-[56px] z-20 px-7 pb-2 shrink-0">
              <div className="max-w-3xl mx-auto">
                {uploadingFileName ? (
                  <div className="flex items-center gap-2 rounded-xl bg-accent-soft px-3.5 py-2 text-[12.5px] text-accent-ink">
                    <Loader2 className="size-3.5 animate-spin shrink-0" />
                    <span className="truncate">
                      "{uploadingFileName}" yükleniyor ve indeksleniyor…
                    </span>
                  </div>
                ) : (
                  <div
                    className={`flex items-center justify-between gap-3 rounded-xl px-3.5 py-2 text-[12.5px] ${
                      notice.tone === 'error'
                        ? 'bg-danger-soft text-danger'
                        : 'bg-accent-soft text-accent-ink'
                    }`}
                  >
                    <span>{notice.text}</span>
                    <button
                      type="button"
                      onClick={clearNotice}
                      aria-label="Bildirimi kapat"
                      className="p-0.5 rounded hover:bg-black/5 cursor-pointer shrink-0"
                    >
                      <X className="size-3.5" />
                    </button>
                  </div>
                )}
              </div>
            </div>
          )}

          {isNotFoundConv ? (
            <div className="flex-1 flex flex-col items-center justify-center px-7 pb-10 animate-[fadeIn_180ms_ease-out]">
              <div className="max-w-sm text-center space-y-4">
                <div className="mx-auto size-11 rounded-2xl bg-sidebar border border-border flex items-center justify-center text-muted">
                  <MessageSquareOff className="size-5" />
                </div>
                <div className="space-y-1.5">
                  <h3 className="font-display text-2xl font-normal text-ink">
                    Sohbet bulunamadı
                  </h3>
                  <p className="text-[13px] text-muted leading-relaxed">
                    Bu sohbet silinmiş olabilir ya da bağlantı geçersiz.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => navigate('/', { replace: true })}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-accent hover:bg-accent-hover text-on-accent text-[13px] font-medium transition-colors cursor-pointer"
                >
                  <ArrowLeft className="size-3.5" />
                  <span>Yeni sohbete dön</span>
                </button>
              </div>
            </div>
          ) : loadingMessages ? (
            <>
              <div className="flex-1 flex items-center justify-center">
                <Loader2 className="size-6 animate-spin text-accent/75" />
              </div>

              <Composer
                key={`composer-${conversationId || 'new'}`}
                onSubmit={handleAsk}
                onPickFile={handlePickFile}
                disabled={true}
              />
            </>
          ) : isEmptyChat ? (
            <div className="flex-1 flex flex-col items-center justify-center px-7 pb-10 animate-[fadeIn_180ms_ease-out]">
              <div className="w-full max-w-3xl flex flex-col items-center gap-6">
                <div className="text-center space-y-2 max-w-md">
                  <h3 className="font-display text-3xl font-normal text-ink tracking-tight">
                    Belgelerinle konuş
                  </h3>
                  <p className="text-[13.5px] text-muted leading-relaxed">
                    {!hasDraftScope && !conversationId
                      ? 'Başlamak için + butonundan belge ekle, metin kutusunda @ yazarak belge seç ya da dosya sürükle.'
                      : 'Seçili kapsam hakkında bir soru sor; tek bir belgeye odaklanmak için @ kullanabilirsin.'}
                  </p>
                </div>

                <div className="w-full">
                  <Composer
                    key={`composer-${conversationId || 'new'}`}
                    onSubmit={handleAsk}
                    onPickFile={handlePickFile}
                    disabled={Boolean(pendingAsk)}
                    centered
                  />
                </div>
              </div>
            </div>
          ) : (
            <>
              <div
                key={`messages-${conversationId || 'chat'}`}
                className="flex-1 flex flex-col animate-[fadeIn_180ms_ease-out]"
              >
                <MessageList
                  messages={serverMessages}
                  pendingAsk={pendingAsk}
                  failedAsk={failedAsk}
                  error={generalFetchError}
                  onRetry={handleRetry}
                />
              </div>

              <Composer
                key={`composer-${conversationId || 'new'}`}
                onSubmit={handleAsk}
                onPickFile={handlePickFile}
                disabled={Boolean(pendingAsk)}
              />
            </>
          )}
        </main>

        {viewerOpen && (
          <>
            <div
              role="separator"
              aria-orientation="vertical"
              aria-label="Kaynak paneli genişliğini ayarla"
              onMouseDown={() => setIsResizingViewer(true)}
              className={`w-1.5 shrink-0 cursor-col-resize relative group transition-colors ${
                isResizingViewer ? 'bg-accent-soft' : 'bg-border'
              }`}
            >
              <div
                className={`absolute inset-y-0 left-1/2 -translate-x-1/2 w-0.5 bg-accent transition-opacity ${
                  isResizingViewer
                    ? 'opacity-100'
                    : 'opacity-0 group-hover:opacity-100'
                }`}
              />
            </div>

            <Suspense fallback={<ViewerFallback width={viewerWidth} />}>
              <DocumentViewer
                doc={viewerDoc}
                highlightedChunkIndex={highlightedChunkIndex}
                activeHit={activeHit}
                isResizing={isResizingViewer}
              />
            </Suspense>
          </>
        )}

        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx"
          onChange={handleFileInputChange}
          className="hidden"
        />
      </div>

      {isDraggingFile && (
        <div className="pointer-events-none fixed inset-0 z-50 bg-bg/75 backdrop-blur-md">
          <div className="absolute inset-3 rounded-2xl border-2 border-accent/70 shadow-[inset_0_0_48px_rgba(27,77,62,0.14)] flex flex-col items-center justify-center gap-3 text-accent">
            <div className="flex items-center gap-3 opacity-85">
              <FileText className="size-6 -rotate-6" strokeWidth={1.6} />
              <FileType className="size-7 -translate-y-1" strokeWidth={1.6} />
              <FolderOpen className="size-6 rotate-6" strokeWidth={1.6} />
            </div>
            <p className="text-[15px] font-medium tracking-tight">
              Dosyayı buraya bırak
            </p>
            <p className="text-[12px] text-accent-ink/75">
              {conversationId
                ? '.pdf veya .docx · yüklenir ve mevcut sohbete eklenir (karma)'
                : '.pdf veya .docx · dosya adıyla doğrudan yüklenir'}
            </p>
          </div>
        </div>
      )}

      <ConfirmModal />
    </div>
  )
}

export default function App() {
  return (
    <Routes>
      <Route
        path="/login"
        element={
          <GuestRoute>
            <Suspense fallback={<PageLoader />}>
              <AuthPage />
            </Suspense>
          </GuestRoute>
        }
      />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <Workspace />
          </ProtectedRoute>
        }
      />
      <Route
        path="/c/:conversationId"
        element={
          <ProtectedRoute>
            <Workspace />
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
