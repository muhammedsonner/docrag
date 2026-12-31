import { useEffect, useRef, useState } from "react";
import { FileText, FileType, FolderOpen, Loader2, X } from "lucide-react";

import {
  askInConversation,
  createConversation,
  deleteConversation,
  deleteDocument,
  getConversationMessages,
  getMe,
  listConversations,
  listDocuments,
  logout,
  renameDocument,
  updateConversation,
  uploadDocument,
} from "./api/docrag";

import ChatHeader from './components/ChatHeader.jsx'
import Composer from './components/Composer.jsx'
import DocumentViewer from './components/DocumentViewer.jsx';
import MessageList from './components/MessageList.jsx';
import Sidebar from './components/Sidebar.jsx'
import AuthPage from "./components/AuthPage.jsx";


function mapServerMessage(m) {
  if (m.role == 'user') {
    return { id: m.id, role: 'user', text: m.content }
  }

  return {
    id: m.id,
    role: 'assistant',
    answer: m.content,
    provider: m.provider,
    model: m.model,
    searchMode: m.search_mode || 'hybrid',
    sources: m.sources || []
  }
}


export default function App() {

  const [user, setUser] = useState(null)
  const [authChecking, setAuthChecking] = useState(true)

  const [documents, setDocuments] = useState([])
  const [conversations, setConversations] = useState([])
  const [activeConversationId, setActiveConversationId] = useState(null)
  const [deletingConvId, setDeletingConvId] = useState(null)
  const [loadingMessages, setLoadingMessages] = useState(false)

  const [selectedDocId, setSelectedDocId] = useState(null)

  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [viewerOpen, setViewerOpen] = useState(false)
  const [viewerWidth, setViewerWidth] = useState(40)
  const [isResizingViewer, setIsResizingViewer] = useState(false)

  const [dropUploading, setDropUploading] = useState(null)
  const [isDraggingFile, setIsDraggingFile] = useState(false)
  const [notice, setNotice] = useState(null)
  const [deletingId, setDeletingId] = useState(null)

  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [searchMode, setSearchMode] = useState('hybrid')
  const [provider, setProvider] = useState('')
  const [loading, setLoading] = useState(false)
  const [chatError, setChatError] = useState(null)
  const [activeSourceKey, setActiveSourceKey] = useState(null)
  const [viewerDocId, setViewerDocId] = useState(null)
  const [viewerMode, setViewerMode] = useState('original')

  const workspaceRef = useRef(null)
  const dragDepthRef = useRef(0)
  const fileInputRef = useRef(null)

  const showNotice = (text, tone = 'info') => {
    setNotice({ text, tone })
  }

  useEffect(() => {
    if (!notice) return

    const timer = setTimeout(() => setNotice(null), 5000)
    return () => clearTimeout(timer)
  }, [notice])

  useEffect(() => {
    getMe()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setAuthChecking(false))
  }, [])

  useEffect(() => {
    if (!user) {
      setDocuments([])
      setConversations([])
      setActiveConversationId(null)
      setMessages([])
      setSelectedDocId(null)
      setViewerDocId(null)
      setActiveSourceKey(null)
      setViewerOpen(false)
      setChatError(null)
      return
    }

    Promise.all([listDocuments(), listConversations()])
      .then(([docs, convs]) => {
        setDocuments(docs)
        setConversations(convs)
      })
      .catch((err) => setChatError(`Veriler yüklenemedi: ${err.message}`))
  }, [user])

  useEffect(() => {
    if (!isResizingViewer) return

    const handleMove = (e) => {
      const container = workspaceRef.current
      if (!container) return

      const rect = container.getBoundingClientRect()
      const pct = ((rect.right - e.clientX) / rect.width) * 100
      setViewerWidth(Math.min(64, Math.max(24, pct)))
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
  }, [isResizingViewer])

  const activeDoc = selectedDocId != null && selectedDocId != 'all'
    ? documents.find((d) => d.id == selectedDocId)
    : null

  const activeMessage = activeSourceKey ? messages.find((m) => m.id == activeSourceKey.msgId) : null
  const activeHit = activeSourceKey && activeMessage
    ? activeMessage.sources?.[activeSourceKey.citeIndex - 1] ?? null
    : null

  const viewerDoc = documents.find((d) => d.id == viewerDocId) || activeDoc || null
  const highlightedChunkIndex = activeHit && viewerDoc && activeHit.document_id == viewerDoc.id
    ? activeHit.chunk_index
    : null

  const refreshDocuments = async () => {
    const docs = await listDocuments()
    setDocuments(docs)
  }

  const handleLogout = async () => {
    try {
      await logout()
    } finally {
      setUser(null)
    }
  }

  const handleNewChat = () => {
    setActiveConversationId(null)
    setSelectedDocId(null)
    setMessages([])
    setChatError(null)
    setActiveSourceKey(null)
    setViewerOpen(false)
    setViewerDocId(null)
  }

  const handleStartChatWithDoc = (docId) => {
    setActiveConversationId(null)
    setSelectedDocId(docId)
    setMessages([])
    setChatError(null)
    setActiveSourceKey(null)
    setViewerOpen(false)
    setViewerDocId(docId === 'all' ? null : docId)
  }

  const handlePreviewDoc = (docId) => {
    if (!docId || docId === 'all') return
    setViewerDocId(docId)
    setViewerMode('original')
    setActiveSourceKey(null)
    setViewerOpen(true)
  }

  const handleClearDoc = () => {
    setSelectedDocId(null)
    if (activeConversationId) {
      updateConversation(activeConversationId, { document_id: null })
        .then((updated) => {
          setConversations((prev) => prev.map((c) => (c.id === updated.id ? updated : c)))
        })
        .catch(() => { })
    }
  }

  const handleSelectConversation = async (conv) => {
    if (loading || conv.id === activeConversationId) return

    setActiveConversationId(conv.id)
    setSelectedDocId(conv.document_id ?? 'all')
    setMessages([])
    setActiveSourceKey(null)
    setViewerOpen(false)
    setViewerDocId(conv.document_id ?? null)
    setChatError(null)

    setLoadingMessages(true)

    try {
      const rows = await getConversationMessages(conv.id)
      setMessages(rows.map(mapServerMessage))
    } catch (err) {
      setMessages([])
      setChatError(`Sohbet geçmişi yüklenemedi: ${err.message}`)
    } finally {
      setLoadingMessages(false)
    }
  }

  const handleRenameConversation = async (convId, newTitle) => {
    try {
      const updated = await updateConversation(convId, { title: newTitle })
      setConversations((prev) => prev.map((c) => (c.id === convId ? updated : c)))
    } catch (err) {
      showNotice(err.message || 'Sohbet adı güncellenemedi.', 'error')
    }
  }

  const handleDeleteConversation = async (conv) => {
    if (!window.confirm(`"${conv.title}" sohbeti silinsin mi?`)) return

    setDeletingConvId(conv.id)

    try {
      await deleteConversation(conv.id)
      setConversations((prev) => prev.filter((c) => c.id != conv.id))
      if (activeConversationId == conv.id) {
        setActiveConversationId(null)
        setMessages([])
        setActiveSourceKey(null)
        setViewerOpen(false)
        setViewerDocId(null)
        setChatError(null)
      }
    } catch (err) {
      showNotice(err.message || 'Sohbet silinemedi.', 'error')
    } finally {
      setDeletingConvId(null)
    }

  }


  const handleUpload = async (file, title = '') => {
    const res = await uploadDocument(file, title)
    await refreshDocuments()
    setSelectedDocId(res.document_id)
    setViewerDocId(res.document_id)
    setChatError(null)

    if (res.already_exists) {
      showNotice(`"${res.title}" zaten sistemde kayıtlı, mevcut belge seçildi.`, 'warn')
    } else {
      showNotice(`"${res.title}" yüklendi (${res.chunk_count} parça).`, 'info')
    }
    return res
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

  const processFile = async (file) => {
    if (!file || dropUploading) return

    const lower = file.name.toLowerCase()
    if (!lower.endsWith('.pdf') && !lower.endsWith('.docx')) {
      showNotice('Yalnızca .pdf ve .docx dosyaları yüklenebilir.', 'error')
      return
    }

    setDropUploading(file.name)
    try {
      await handleUpload(file, '')
    } catch (err) {
      showNotice(err.message || 'Belge yüklenirken hata oluştu.', 'error')
    } finally {
      setDropUploading(null)
    }
  }

  const handlePickFile = () => {
    fileInputRef.current?.click()
  }

  const handleFileInputChange = (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (file) processFile(file)
  }

  const handleDrop = async (e) => {
    e.preventDefault()
    dragDepthRef.current = 0
    setIsDraggingFile(false)
    const dropped = e.dataTransfer?.files?.[0]
    if (dropped) processFile(dropped)
  }

  const handleRenameDoc = async (docId, newTitle) => {
    try {
      const updated = await renameDocument(docId, newTitle)
      setDocuments((prev) => prev.map((d) => (d.id === docId ? updated : d)))
      showNotice(`Belge adı "${updated.title}" olarak güncellendi.`, 'info')
    } catch (err) {
      showNotice(err.message || 'Belge adı güncellenemedi.', 'error')
    }
  }

  const handleSelectDoc = (docId) => {
    setSelectedDocId(docId)

    if (docId != null && docId != 'all') {
      setViewerDocId(docId)
      setViewerMode('original')
      setActiveSourceKey(null)
    }

    if (activeConversationId) {
      const scopeDocId = docId == 'all' ? null : docId

      updateConversation(activeConversationId, { document_id: scopeDocId })
        .then((updated) => {
          setConversations((prev) => prev.map((c) => (c.id == updated.id ? updated : c)))
        })
        .catch(() => { })
    }
  }

  const handleSelectSource = (message, citeIndex) => {
    const hit = message.sources?.[citeIndex - 1]
    setActiveSourceKey({ msgId: message.id, citeIndex })

    if (hit) {
      setViewerDocId(hit.document_id)
    }

    setViewerMode('text')
    setViewerOpen(true)
  }

  const handleDeleteDoc = async (doc) => {

    if (!window.confirm(`"${doc.title}" belgesi silinsin mi?`)) return
    setDeletingId(doc.id)

    try {
      await deleteDocument(doc.id)
      setDocuments((prev) => prev.filter((d) => d.id !== doc.id))

      if (selectedDocId === doc.id) setSelectedDocId(null)
      if (viewerDocId === doc.id) setViewerDocId(null)
      if (activeHit?.document_id === doc.id) setActiveSourceKey(null)
    } catch (err) {
      setChatError(`Belge silinemedi: ${err.message}`)
    } finally {
      setDeletingId(null)
    }
  }

  const handleAsk = async (promptOverride) => {
    const query = (typeof promptOverride == 'string' ? promptOverride : draft).trim()

    if (!query || loading) return

    setChatError(null)
    if (typeof promptOverride != 'string') setDraft('')

    const scopeDocId = selectedDocId == 'all' ? null : selectedDocId
    const tempUserId = `temp-u-${Date.now()}`

    setMessages((prev) => [...prev, { id: tempUserId, role: 'user', text: query }])
    setLoading(true)

    try {
      let convId = activeConversationId
      if (!convId) {
        const created = await createConversation({ documentId: scopeDocId })
        convId = created.id
        setActiveConversationId(convId)
        setConversations((prev) => [created, ...prev])
      }

      const res = await askInConversation(convId, {
        query,
        documentId: scopeDocId,
        searchMode,
        provider: provider || null
      })

      setConversations((prev) => [
        res.conversation,
        ...prev.filter((c) => c.id != res.conversation.id),
      ])

      setMessages((prev) => [
        ...prev.filter((m) => m.id != tempUserId),
        mapServerMessage(res.user_message),
        mapServerMessage(res.assistant_message)
      ])
    } catch (err) {
      setChatError(err.message || 'Yanıt alınamadı.')
    } finally {
      setLoading(false)
    }
  }

  const activeConversation = conversations.find((c) => c.id === activeConversationId) || null
  const hasScope = selectedDocId !== null
  const isEmptyChat = messages.length === 0 && !loading && !loadingMessages && !chatError
  const headerTitle = activeConversation
    ? activeConversation.title
    : activeDoc
      ? activeDoc.title
      : selectedDocId === 'all'
        ? 'Tüm belgeler'
        : ''

  if (authChecking) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-bg text-muted">
        <Loader2 className="size-5 animate-spin" />
      </div>
    )
  }

  if (!user) {
    return <AuthPage onSuccess={setUser} />
  }

  return (
    <div
      onDragEnter={handleDragEnter}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      className="relative h-screen flex overflow-hidden bg-bg text-ink"
    >
      <Sidebar
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        user={user}
        onLogout={handleLogout}
        conversations={conversations}
        activeConversationId={activeConversationId}
        onNewChat={handleNewChat}
        onStartChatWithDoc={handleStartChatWithDoc}
        onPreviewDoc={handlePreviewDoc}
        onSelectConversation={handleSelectConversation}
        onRenameConversation={handleRenameConversation}
        onDeleteConversation={handleDeleteConversation}
        deletingConvId={deletingConvId}
        documents={documents}
        selectedDocId={selectedDocId}
        onSelectDoc={handleSelectDoc}
        onPickFile={handlePickFile}
        onRenameDoc={handleRenameDoc}
        onDeleteDoc={handleDeleteDoc}
        deletingId={deletingId}
        uploading={Boolean(dropUploading)}
      />

      <div ref={workspaceRef} className="flex-1 min-w-0 flex">
        <main className="flex-1 min-w-0 flex flex-col">
          <ChatHeader
            title={headerTitle}
            showViewerButton={!isEmptyChat || viewerOpen}
            viewerOpen={viewerOpen}
            onToggleViewer={() => setViewerOpen((v) => !v)}
          />

          {(dropUploading || notice) && (
            <div className="px-7 pb-2 shrink-0">
              <div className="max-w-3xl mx-auto">
                {dropUploading ? (
                  <div className="flex items-center gap-2 rounded-xl bg-accent-soft px-3.5 py-2 text-[12.5px] text-accent-ink">
                    <Loader2 className="size-3.5 animate-spin shrink-0" />
                    <span className="truncate">
                      "{dropUploading}" yükleniyor ve indeksleniyor…
                    </span>
                  </div>
                ) : (
                  <div
                    className={`flex items-center justify-between gap-3 rounded-xl px-3.5 py-2 text-[12.5px] ${notice.tone === 'error'
                      ? 'bg-danger-soft text-danger'
                      : 'bg-accent-soft text-accent-ink'
                      }`}
                  >
                    <span>{notice.text}</span>
                    <button
                      type="button"
                      onClick={() => setNotice(null)}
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

          {loadingMessages ? (
            <>
              <div className="flex-1 flex items-center justify-center">
                <Loader2 className="size-6 animate-spin text-accent/75" />
              </div>

              <Composer
                value={draft}
                onChange={setDraft}
                onSubmit={handleAsk}
                disabled={true}
                locked={!hasScope}
                uploading={Boolean(dropUploading)}
                documents={documents}
                selectedDocId={selectedDocId}
                onSelectDoc={handleSelectDoc}
                onClearDoc={handleClearDoc}
                onPreviewDoc={handlePreviewDoc}
                onPickFile={handlePickFile}
                searchMode={searchMode}
                onSearchModeChange={setSearchMode}
                provider={provider}
                onProviderChange={setProvider}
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
                    {!hasScope
                      ? 'Başlamak için + butonundan bilgisayarından belge yükle ya da kayıtlı belgelerinden ekle.'
                      : 'Seçili kapsam hakkında bir soru sor; cevaplar doğrudan ilgili kaynaklara dayandırılsın.'}
                  </p>
                </div>

                <div className="w-full">
                  <Composer
                    value={draft}
                    onChange={setDraft}
                    onSubmit={handleAsk}
                    disabled={loading}
                    locked={!hasScope}
                    uploading={Boolean(dropUploading)}
                    documents={documents}
                    selectedDocId={selectedDocId}
                    onSelectDoc={handleSelectDoc}
                    onClearDoc={handleClearDoc}
                    onPreviewDoc={handlePreviewDoc}
                    onPickFile={handlePickFile}
                    searchMode={searchMode}
                    onSearchModeChange={setSearchMode}
                    provider={provider}
                    onProviderChange={setProvider}
                    centered
                  />
                </div>
              </div>
            </div>
          ) : (
            <>
              <div
                key={activeConversationId || 'chat'}
                className="flex-1 min-h-0 flex flex-col animate-[fadeIn_180ms_ease-out]"
              >
                <MessageList
                  messages={messages}
                  loading={loading}
                  error={chatError}
                  activeSourceKey={activeSourceKey}
                  onSelectSource={handleSelectSource}
                />
              </div>

              <Composer
                value={draft}
                onChange={setDraft}
                onSubmit={handleAsk}
                disabled={loading}
                locked={!hasScope}
                uploading={Boolean(dropUploading)}
                documents={documents}
                selectedDocId={selectedDocId}
                onSelectDoc={handleSelectDoc}
                onClearDoc={handleClearDoc}
                onPreviewDoc={handlePreviewDoc}
                onPickFile={handlePickFile}
                searchMode={searchMode}
                onSearchModeChange={setSearchMode}
                provider={provider}
                onProviderChange={setProvider}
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
              className={`w-1.5 shrink-0 cursor-col-resize relative group transition-colors
                ${isResizingViewer ? 'bg-accent-soft' : 'bg-border'}`}
            >
              <div className={`absolute inset-y-0 left-1/2 -translate-x-1/2 w-0.5 bg-accent transition-opacity 
                ${isResizingViewer ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'}`}>
              </div>
            </div>

            <DocumentViewer
              width={viewerWidth}
              doc={viewerDoc}
              viewMode={viewerMode}
              onViewModeChange={setViewerMode}
              highlightedChunkIndex={highlightedChunkIndex}
              activeHit={activeHit}
              isResizing={isResizingViewer}
              onClose={() => setViewerOpen(false)}
            />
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
              .pdf veya .docx · dosya adıyla doğrudan yüklenir
            </p>
          </div>
        </div>
      )}

    </div>
  )
}
