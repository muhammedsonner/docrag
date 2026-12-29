import { useEffect, useRef, useState } from "react";
import { askDocuments, deleteDocument, getHealth, listDocuments, uploadDocument } from "./api/docrag";
import ChatHeader from './components/ChatHeader.jsx'
import Composer from './components/Composer.jsx'
import DocumentViewer from './components/DocumentViewer.jsx';
import MessageList from './components/MessageList.jsx';
import Sidebar from './components/Sidebar.jsx'
import UploadModal from './components/UploadModal.jsx'

export default function App() {

  const [documents, setDocuments] = useState([])
  const [health, setHealth,] = useState(null)
  const [selectedDocId, setSelectedDocId] = useState(null)

  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [viewerOpen, setViewerOpen] = useState(false)
  const [viewerWidth, setViewerWidth] = useState(40)
  const [isResizing, setIsResizing] = useState(false)

  const [uploadOpen, setUploadOpen] = useState(false)
  const [deletingId, setDeletingId] = useState(null)

  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [searchMode, setSearchMode] = useState('hybrid')
  const [provider, setProvider] = useState('')
  const [loading, setLoading] = useState(false)
  const [chatError, setChatError] = useState(null)
  const [activeSourceKey, setActiveSourceKey] = useState(null)

  const workspaceRef = useRef(null)


  useEffect(() => {
    listDocuments()
      .then(setDocuments)
      .catch((err) => setChatError(`Belgeler yüklenemedi: ${err.message}`))

    getHealth()
      .then(setHealth)
      .catch(() => { })

  }, [])

  useEffect(() => {
    if (!isResizing) return

    const handleMove = (e) => {
      const container = workspaceRef.current

      if (!container) return

      const rect = container.getBoundingClientRect()
      const pct = ((rect.right - e.clientX) / rect.width) * 100
      setViewerWidth(Math.min(64, Math.max(24, pct)))
    }

    const handleUp = () => setIsResizing(false)

    document.body.style.userSelect = 'none'
    document.body.style.cursor = 'col-resize'
    window.addEventListener('mousemove', handleMove)
    window.addEventListener('mouseup', handleUp)

    return () => {
      document.body.style.userSelect = ''
      document.body.style.cursor = ''
      window.removeEventListener('mousemove', handleMove)
      window.removeEventListener('mouseup', handleup)
    }
  }, [isResizing])

  const activeDoc = documents.find((d) => d.id == selectedDocId)
  const activeMessage = activeSourceKey ? messages.find((m) => m.id == activeSourceKey.msgId) : null
  const viewerSources = activeMessage?.sources || []

  const refreshDocuments = async () => {
    const docs = await listDocuments()
    setDocuments(docs)
  }

  const handleUpload = async (File, title) => {
    const res = await uploadDocument(File, title)
    await refreshDocuments()
    setSelectedDocId(res.document_id)
    setChatError(null)
  }

  const handleDeleteDoc = async (doc) => {

    if (!window.confirm(`"${doc.title}" belgesi silinsin mi?`)) return
    setDeletingId(doc.id)

    try {
      await deleteDocument(doc.id)
      setDocuments((prev) => Filter((d) => d.id != doc.id))

      if (selectedDocId == doc.id) setSelectedDocId(null)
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
        documentId: selectedDocId,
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

  const handleSelectSource = (message, citeIndex) => {
    setActiveSourceKey({ msgId: message.id, citeIndex })
    setViewerOpen(true)
  }

  return (
    <div className="h-screen flex overflow-hidden bg-bg text-ink">
      {sidebarOpen && (
        <Sidebar
          documents={documents}
          selectedDocId={selectedDocId}
          onSelectDoc={setSelectedDocId}
          onOpenUpload={() => setSidebarOpen(false)}
          health={health}
        />
      )}

      <div ref={workspaceRef} className="flex-1 min-w-0 flex">
        <main className="flex-1 min-w-0 flex flex-col">
          <ChatHeader
            title={activeDoc ? activeDoc.title : 'Tüm belgeler'}
            sidebarOpen={sidebarOpen}
            onOpenSidebar={() => setSidebarOpen(true)}
            viewerOpen={viewerOpen}
            onToggleViewer={() => setViewerOpen((v) => !v)}
          />

          <MessageList
            messages={messages}
            loading={loading}
            error={chatError}
            hasDocuments={documents.length > 0}
            activeSourceKey={activeSourceKey}
            onSelectSource={handleSelectSource}
            onPickPrompt={(prompt) => handleAsk(prompt)}
          />

          <Composer
            value={draft}
            onChange={setDraft}
            onSubmit={handleAsk}
            disabled={loading}
            searchMode={searchMode}
            onSearchModeChange={setSearchMode}
            provider={provider}
            onProviderChange={setProvider}
          />

        </main>

        {viewerOpen && (
          <>
            <div
              role="separator"
              aria-orientation="vertical"
              aria-label="Kaynak paneli genişliğini ayarla"
              onMouseDown={() => setIsResizing(true)}
              className={`w-1.5 shrink-0 cursor-col-resize relative group transition-colors
                ${isResizing ? 'bg-accent-soft' : 'bg-border'}`}
            >
              <div className={`absolute inset-y-0 left-1/2 -translate-x-1/2 w-0.5 bg-accent transition-opacity 
                ${isResizing ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'}`}>
              </div>
            </div>

            <DocumentViewer
              width={viewerWidth}
              sources={viewerSources}
              activeCiteIndex={activeSourceKey?.citeIndex ?? null}
              onSelectCite={(citeIndex) => setActiveSourceKey((prev) => (prev ? { ...prev, citeIndex } : null))}
              onClose={() => setViewerOpen(false)}
            />
          </>
        )}

        <UploadModal
          isOpen={uploadOpen}
          onClose={() => setUploadOpen(false)}
          onUpload={handleUpload}
        />

      </div>

    </div>
  )

  return (
    <>

    </>
  )
}
