import { useEffect, useRef, useState } from "react";
import { FileText, FileType, FolderOpen, Loader2, X } from "lucide-react";
import { askDocuments, deleteDocument, getHealth, listDocuments, uploadDocument, renameDocument } from "./api/docrag";
import ChatHeader from './components/ChatHeader.jsx'
import Composer from './components/Composer.jsx'
import DocumentViewer from './components/DocumentViewer.jsx';
import MessageList from './components/MessageList.jsx';
import Sidebar from './components/Sidebar.jsx'

export default function App() {

  const [documents, setDocuments] = useState([])
  const [health, setHealth] = useState(null)
  const [selectedDocId, setSelectedDocId] = useState(null)

  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [sidebarWidth, setSidebarWidth] = useState(240)
  const [viewerOpen, setViewerOpen] = useState(false)
  const [viewerWidth, setViewerWidth] = useState(40)
  const [resizeTarget, setResizeTarget] = useState(null)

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
    listDocuments()
      .then(setDocuments)
      .catch((err) => setChatError(`Belgeler yüklenemedi: ${err.message}`))

    getHealth()
      .then(setHealth)
      .catch(() => { })

  }, [])

  useEffect(() => {
    if (!resizeTarget) return

    const handleMove = (e) => {
      if (resizeTarget === 'sidebar') {
        setSidebarWidth(Math.min(420, Math.max(180, e.clientX)))
        return
      }

      const container = workspaceRef.current
      if (!container) return

      const rect = container.getBoundingClientRect()
      const pct = ((rect.right - e.clientX) / rect.width) * 100
      setViewerWidth(Math.min(64, Math.max(24, pct)))
    }

    const handleUp = () => setResizeTarget(null)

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
  }, [resizeTarget])

  const activeDoc = typeof selectedDocId === 'number'
    ? documents.find((d) => d.id === selectedDocId)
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

    if (typeof docId === 'number') {
      setViewerDocId(docId)
      setViewerMode('original')
      setActiveSourceKey(null)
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

    const userMsg = { id: `u-${Date.now()}`, role: 'user', text: query }

    setMessages((prev) => [...prev, userMsg])
    setLoading(true)

    try {
      const res = await askDocuments({
        query,
        documentId: selectedDocId === 'all' ? null : selectedDocId,
        searchMode,
        provider: provider || null
      })

      const assistantMsg = {
        id: `a-${Date.now()}`,
        role: 'assistant',
        answer: res.answer,
        provider: res.provider,
        model: res.model,
        searchMode,
        sources: res.sources || []
      }

      setMessages((prev) => [...prev, assistantMsg])
    } catch (err) {
      setChatError(err.message || 'Yanıt alınamadı.')
    } finally {
      setLoading(false)
    }
  }

  const hasScope = selectedDocId !== null
  const isEmptyChat = messages.length === 0 && !loading && !chatError
  const headerTitle = activeDoc
    ? activeDoc.title
    : selectedDocId === 'all'
      ? 'Tüm belgeler'
      : ''

  return (
    <div
      onDragEnter={handleDragEnter}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      className="relative h-screen flex overflow-hidden bg-bg text-ink"
    >
      {sidebarOpen && (
        <>
          <Sidebar
            width={sidebarWidth}
            documents={documents}
            selectedDocId={selectedDocId}
            onSelectDoc={handleSelectDoc}
            onPickFile={handlePickFile}
            onRenameDoc={handleRenameDoc}
            onDeleteDoc={handleDeleteDoc}
            deletingId={deletingId}
            uploading={Boolean(dropUploading)}
            onClose={() => setSidebarOpen(false)}
            health={health}
          />
          <div
            role="separator"
            aria-orientation="vertical"
            aria-label="Sol panel genişliğini ayarla"
            onMouseDown={() => setResizeTarget('sidebar')}
            className={`w-1 shrink-0 cursor-col-resize relative group transition-colors ${
              resizeTarget === 'sidebar' ? 'bg-accent-soft' : 'bg-border'
            }`}
          >
            <div
              className={`absolute inset-y-0 left-1/2 -translate-x-1/2 w-0.5 bg-accent transition-opacity ${
                resizeTarget === 'sidebar' ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'
              }`}
            />
          </div>
        </>
      )}

      <div ref={workspaceRef} className="flex-1 min-w-0 flex">
        <main className="flex-1 min-w-0 flex flex-col">
          <ChatHeader
            title={headerTitle}
            sidebarOpen={sidebarOpen}
            onOpenSidebar={() => setSidebarOpen(true)}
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

          {isEmptyChat ? (
            <div className="flex-1 flex flex-col items-center justify-center px-7 pb-10">
              <div className="w-full max-w-3xl flex flex-col items-center gap-6">
                <div className="text-center space-y-2 max-w-md">
                  <h3 className="font-display text-3xl font-normal text-ink tracking-tight">
                    Belgelerinle konuş
                  </h3>
                  <p className="text-[13.5px] text-muted leading-relaxed">
                    {!hasScope
                      ? 'Başlamak için + butonundan bir belge yükle, sürükleyip bırak veya sol panelden seçim yap.'
                      : 'Yüklü belgeler hakkında bir soru sor; cevaplar doğrudan ilgili kaynaklara dayandırılsın.'}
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
              <MessageList
                messages={messages}
                loading={loading}
                error={chatError}
                activeSourceKey={activeSourceKey}
                onSelectSource={handleSelectSource}
              />

              <Composer
                value={draft}
                onChange={setDraft}
                onSubmit={handleAsk}
                disabled={loading}
                locked={!hasScope}
                uploading={Boolean(dropUploading)}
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
              onMouseDown={() => setResizeTarget('viewer')}
              className={`w-1.5 shrink-0 cursor-col-resize relative group transition-colors
                ${resizeTarget === 'viewer' ? 'bg-accent-soft' : 'bg-border'}`}
            >
              <div className={`absolute inset-y-0 left-1/2 -translate-x-1/2 w-0.5 bg-accent transition-opacity 
                ${resizeTarget === 'viewer' ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'}`}>
              </div>
            </div>

            <DocumentViewer
              width={viewerWidth}
              doc={viewerDoc}
              viewMode={viewerMode}
              onViewModeChange={setViewerMode}
              highlightedChunkIndex={highlightedChunkIndex}
              activeHit={activeHit}
              isResizing={resizeTarget !== null}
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
