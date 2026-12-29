async function request(url, options = {}) {
  const res = await fetch(url, options);
  const data = await res.json().catch(() => null);

  if (!res.ok) {
    const message = data?.detail || `İstek başarısız (${res.status})`;
    throw new Error(message);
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