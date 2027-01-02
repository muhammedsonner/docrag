async function request(url, options = {}) {
  const res = await fetch(url, {
    credentials: 'include',
    ...options
  });
  const data = await res.json().catch(() => null);

  if (!res.ok) {
    let message = `İstek başarısız (${res.status})`;

    if (typeof data?.detail == 'string') {
      message = data.detail
    } else if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
      message = data.detail[0].msg
    } else if (res.status === 413) {
      message = 'Dosya boyutu sunucu sınırını aşıyor. Lütfen 4 MB altında bir dosya seçin.'
    }

    const err = new Error(message)
    err.status = res.status

    throw err;
  }

  return data;
}

export function getHealth({ signal } = {}) {
  return request("/api/health", { signal });
}

export function listDocuments({ signal } = {}) {
  return request('/api/documents', { signal })
}

export function uploadDocument(file, title = '') {
  const form = new FormData()
  form.append('file', file)
  if (title.trim()) {
    form.append('title', title.trim())
  }

  return request('/api/documents', {
    method: 'POST',
    body: form
  })
}

export function deleteDocument(documentId) {
  return request(`/api/documents/${documentId}`, {
    method: 'DELETE'
  })
}

export function askDocuments({ query, documentId = null, searchMode = 'hybrid', provider = null, topK = 5 }) {
  return request('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query,
      document_id: documentId,
      search_mode: searchMode,
      provider: provider || null,
      top_k: topK
    }),
  })
}

export function getDocumentChunks(documentId, { signal } = {}) {
  return request(`/api/documents/${documentId}/chunks`, { signal })
}

export function getDocumentFileUrl(documentId, download = false) {
  return `/api/documents/${documentId}/file${download ? '?download=true' : ''}`
}

export function renameDocument(documentId, title) {
  return request(`/api/documents/${documentId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title })
  })
}

// --- Auth ---

export function getMe({ signal } = {}) {
  return request('/api/auth/me', { signal })
}

export function register({ email, fullName, password }) {
  return request('/api/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      email,
      full_name: fullName,
      password
    })
  })
}

export function login({ email, password }) {
  return request('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password })
  })
}

export function logout() {
  return request('/api/auth/logout', { method: 'POST' })
}


// --- Conversations ---

export function listConversations({ signal } = {}) {
  return request('/api/conversations', { signal })
}

export function createConversation({
  documentId = null,
  documentIds = null,
  title = null,
} = {}) {
  return request('/api/conversations', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      document_id: documentId,
      document_ids: documentIds,
      title,
    }),
  })
}

export function addDocumentsToConversation(conversationId, documentIds) {
  return request(`/api/conversations/${conversationId}/documents`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ document_ids: documentIds }),
  })
}

export function getConversationMessages(conversationId, { signal } = {}) {
  return request(`/api/conversations/${conversationId}/messages`, { signal })
}

export function updateConversation(conversationId, payload) {
  return request(`/api/conversations/${conversationId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
}

export function deleteConversation(conversationId) {
  return request(`/api/conversations/${conversationId}`, { method: 'DELETE' })
}

export function askInConversation(
  conversationId,
  {
    query,
    documentId = null,
    targetDocumentIds = null,
    searchMode = 'hybrid',
    provider = null,
    topK = 5,
  }
) {
  return request(`/api/conversations/${conversationId}/ask`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query,
      document_id: documentId,
      target_document_ids:
        targetDocumentIds && targetDocumentIds.length > 0
          ? targetDocumentIds
          : null,
      search_mode: searchMode,
      provider: provider || null,
      top_k: topK,
    }),
  })
}

export async function askInConversationStream(
  conversationId,
  {
    query,
    documentId = null,
    targetDocumentIds = null,
    searchMode = 'hybrid',
    provider = null,
    topK = 5,
    onStatus,
    onSources,
    onMeta,
    onToken,
  }
) {
  const res = await fetch(`/api/conversations/${conversationId}/ask/stream`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query,
      document_id: documentId,
      target_document_ids:
        targetDocumentIds && targetDocumentIds.length > 0
          ? targetDocumentIds
          : null,
      search_mode: searchMode,
      provider: provider || null,
      top_k: topK,
    }),
  })

  if (!res.ok) {
    const data = await res.json().catch(() => null)
    let message = `İstek başarısız (${res.status})`
    if (typeof data?.detail === 'string') {
      message = data.detail
    } else if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
      message = data.detail[0].msg
    }
    const err = new Error(message)
    err.status = res.status
    throw err
  }

  if (!res.body) {
    throw new Error('Tarayıcı yanıt akışını (stream) desteklemiyor.')
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  let donePayload = null

  const processBlock = (rawBlock) => {
    const block = rawBlock.trim()
    if (!block) return

    let eventName = 'message'
    const dataLines = []
    for (const line of block.split('\n')) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim()
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trimStart())
      }
    }

    if (dataLines.length === 0) return
    const payload = JSON.parse(dataLines.join('\n'))

    if (eventName === 'status') {
      onStatus?.(payload)
    } else if (eventName === 'sources') {
      onSources?.(payload)
    } else if (eventName === 'meta') {
      onMeta?.(payload)
    } else if (eventName === 'token') {
      if (payload?.delta) onToken?.(payload.delta)
    } else if (eventName === 'done') {
      donePayload = payload
    } else if (eventName === 'error') {
      const err = new Error(payload?.detail || 'Yanıt üretilirken hata oluştu.')
      err.status = payload?.status || 502
      throw err
    }
  }

  while (true) {
    const { value, done } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')

    let sepIndex = buffer.indexOf('\n\n')
    while (sepIndex !== -1) {
      const block = buffer.slice(0, sepIndex)
      buffer = buffer.slice(sepIndex + 2)
      processBlock(block)
      sepIndex = buffer.indexOf('\n\n')
    }
  }

  buffer += decoder.decode().replace(/\r\n/g, '\n')
  if (buffer.trim()) {
    processBlock(buffer)
  }

  if (!donePayload) {
    throw new Error('Yanıt akışı beklenmedik şekilde sonlandı.')
  }

  return donePayload
}

// --- Speech-to-Text (Dikte) ---

export function getTranscribeStatus({ signal } = {}) {
  return request('/api/transcribe/status', { signal })
}

export function transcribeAudio(wavBlob, filename = 'dictation.wav') {
  const form = new FormData()
  form.append('file', wavBlob, filename)
  return request('/api/transcribe', {
    method: 'POST',
    body: form,
  })
}