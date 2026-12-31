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
    }

    const err = new Error(message)
    err.status = res.status

    throw err;
  }

  return data;
}

export function getHealth() {
  return request("/api/health");
}

export function listDocuments() {
  return request('/api/documents')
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

export function getDocumentChunks(documentId) {
  return request(`/api/documents/${documentId}/chunks`)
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

export function getMe() {
  return request('/api/auth/me')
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

export function listConversations() {
  return request('/api/conversations')
}

export function createConversation({ documentId = null, title = null } = {}) {
  return request('/api/conversations', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ document_id: documentId, title })
  })
}

export function getConversationMessages(conversationId) {
  return request(`/api/conversations/${conversationId}/messages`)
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

export function askInConversation(conversationId, { query, documentId = null, searchMode = 'hybrid', provider = null, topK = 5 }) {
  return request(`/api/conversations/${conversationId}/ask`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query,
      document_id: documentId,
      search_mode: searchMode,
      provider: provider || null,
      top_k: topK
    })
  })
}