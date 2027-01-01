import { useCallback } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import {
  addDocumentsToConversation,
  askInConversationStream,
  createConversation,
  deleteConversation,
  getConversationMessages,
  listConversations,
  updateConversation,
} from '../api/docrag.js'
import { useUiStore } from '../stores/useUiStore.js'

export const convKeys = {
  all: ['conversations'],
  messages: (id) => ['messages', id],
}

export function getConversationDocIds(conv) {
  if (!conv) return []
  if (Array.isArray(conv.document_ids) && conv.document_ids.length > 0) {
    return conv.document_ids
  }
  return conv.document_id ? [conv.document_id] : []
}

export function mapServerMessage(m) {
  if (m.role === 'user') {
    return { id: m.id, role: 'user', text: m.content }
  }

  return {
    id: m.id,
    role: 'assistant',
    answer: m.content,
    provider: m.provider,
    model: m.model,
    searchMode: m.search_mode || 'hybrid',
    sources: m.sources || [],
  }
}

export function isRateLimitError(err) {
  if (err?.status === 429) return true
  const msg = String(err?.message || '').toLowerCase()
  return /429|rate[\s_-]?limit|too many requests|quota|resource_exhausted|\brpm\b|\brpd\b|\btpm\b/.test(
    msg
  )
}

export function useConversations(enabled = true) {
  return useQuery({
    queryKey: convKeys.all,
    queryFn: ({ signal }) => listConversations({ signal }),
    enabled,
  })
}

export function useConversationMessages(conversationId) {
  return useQuery({
    queryKey: convKeys.messages(conversationId),
    queryFn: ({ signal }) => getConversationMessages(conversationId, { signal }),
    enabled: Boolean(conversationId),
    select: (rows) => rows.map(mapServerMessage),
  })
}

export function usePrefetchConversationMessages() {
  const queryClient = useQueryClient()

  return useCallback(
    (conversationId) => {
      if (!conversationId) return
      queryClient.prefetchQuery({
        queryKey: convKeys.messages(conversationId),
        queryFn: ({ signal }) =>
          getConversationMessages(conversationId, { signal }),
        staleTime: 30_000,
      })
    },
    [queryClient]
  )
}

export function useCreateConversation() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: createConversation,
    onSuccess: (created) => {
      queryClient.setQueryData(convKeys.all, (old = []) => [
        created,
        ...old.filter((c) => c.id !== created.id),
      ])
    },
  })
}

export function useAddDocumentsToConversation() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ convId, documentIds }) =>
      addDocumentsToConversation(convId, documentIds),
    onSuccess: (updated, variables) => {
      queryClient.setQueryData(convKeys.all, (old = []) =>
        old.map((c) => (c.id === updated.id ? updated : c))
      )
      const count = getConversationDocIds(updated).length
      const docTitle = variables?.docTitle
      const msg = docTitle
        ? count > 1
          ? `"${docTitle}" sohbete eklendi (${count} belge · karma arama aktif).`
          : `"${docTitle}" sohbete eklendi.`
        : count > 1
          ? `Belge sohbete eklendi (${count} belge · karma arama aktif).`
          : 'Belge sohbete eklendi.'
      useUiStore.getState().showNotice(msg, 'info')
    },
    onError: (err) => {
      useUiStore
        .getState()
        .showNotice(err.message || 'Belge sohbete eklenemedi.', 'error')
    },
  })
}

export function useUpdateConversation() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ convId, payload }) => updateConversation(convId, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(convKeys.all, (old = []) =>
        old.map((c) => (c.id === updated.id ? updated : c))
      )
    },
    onError: (err, variables) => {
      if (variables?.payload && 'title' in variables.payload) {
        useUiStore
          .getState()
          .showNotice(err.message || 'Sohbet adı güncellenemedi.', 'error')
      }
    },
  })
}

export function useDeleteConversation() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: async (convId) => {
      if (useUiStore.getState().pendingAsks[convId]) {
        throw new Error(
          'Bu sohbette yanıt üretiliyor; tamamlanana kadar silinemez.'
        )
      }
      return deleteConversation(convId)
    },
    onSuccess: (_data, convId) => {
      queryClient.setQueryData(convKeys.all, (old = []) =>
        old.filter((c) => c.id !== convId)
      )
      queryClient.removeQueries({ queryKey: convKeys.messages(convId) })
      useUiStore.getState().clearFailedAsk(convId)
    },
    onError: (err) => {
      useUiStore
        .getState()
        .showNotice(err.message || 'Sohbet silinemedi.', 'error')
    },
  })
}

export function useAskInConversation() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  const askMutation = useMutation({
    mutationKey: ['ask-in-conversation'],
    mutationFn: async ({
      conversationId,
      query,
      documentIds = [],
      allDocs = false,
      targetDocumentIds = null,
      searchMode,
      provider,
    }) => {
      const cleanQuery = query.trim()
      const cleanTargets = Array.isArray(targetDocumentIds)
        ? [...new Set(targetDocumentIds.filter(Boolean))]
        : []
      const tempId = `temp-u-${Date.now()}`
      const ui = useUiStore.getState()

      let convId = conversationId || null
      let isNewConv = false

      if (!convId) {
        // Yeni sohbet oluştururken: @ ile seçilen belgeler + ön seçili belgeler sohbete bağlanır
        const initialDocIds = allDocs
          ? []
          : [...new Set([...(documentIds || []), ...cleanTargets])]

        ui.setPendingAsk('__new__', {
          tempId,
          query: cleanQuery,
          targetDocumentIds: cleanTargets,
          startedAt: Date.now(),
        })

        try {
          const created = await createConversation({
            documentIds: initialDocIds.length > 0 ? initialDocIds : null,
          })
          convId = created.id
          isNewConv = true

          queryClient.setQueryData(convKeys.all, (old = []) => [
            created,
            ...old.filter((c) => c.id !== created.id),
          ])
          queryClient.setQueryData(convKeys.messages(convId), [])

          const latestUi = useUiStore.getState()
          latestUi.clearDraftScope()
          latestUi.clearPendingAsk('__new__')
          latestUi.setPendingAsk(convId, {
            tempId,
            query: cleanQuery,
            targetDocumentIds: cleanTargets,
            startedAt: Date.now(),
          })

          if (window.location.pathname === '/') {
            navigate(`/c/${convId}`, {
              state: { justCreatedConvId: convId },
            })
          }
        } catch (err) {
          useUiStore.getState().setFailedAsk('__new__', {
            tempId,
            query: cleanQuery,
            documentIds,
            allDocs,
            targetDocumentIds: cleanTargets,
            error: err.message || 'Sohbet oluşturulamadı.',
            isRateLimit: isRateLimitError(err),
          })
          throw err
        }
      } else {
        ui.setPendingAsk(convId, {
          tempId,
          query: cleanQuery,
          targetDocumentIds: cleanTargets,
          startedAt: Date.now(),
        })
      }

      try {
        const res = await askInConversationStream(convId, {
          query: cleanQuery,
          targetDocumentIds: cleanTargets.length > 0 ? cleanTargets : null,
          searchMode,
          provider: provider || null,
          onStatus: (statusPayload) => {
            useUiStore.getState().updatePendingAsk(convId, {
              statusText: statusPayload?.message || '',
              streamStage: statusPayload?.stage || 'searching',
            })
          },
          onSources: (sourcesPayload) => {
            useUiStore.getState().updatePendingAsk(convId, {
              streamSources: sourcesPayload?.sources || [],
              streamSearchMode: sourcesPayload?.search_mode || searchMode,
            })
          },
          onMeta: (metaPayload) => {
            useUiStore.getState().updatePendingAsk(convId, {
              streamProvider: metaPayload?.provider || null,
              streamModel: metaPayload?.model || null,
            })
          },
          onToken: (delta) => {
            useUiStore.getState().appendPendingToken(convId, delta)
          },
        })

        queryClient.setQueryData(convKeys.all, (old = []) => [
          res.conversation,
          ...old.filter((c) => c.id !== res.conversation.id),
        ])

        const existing = queryClient.getQueryData(convKeys.messages(convId))
        if (Array.isArray(existing) || isNewConv) {
          queryClient.setQueryData(convKeys.messages(convId), (old = []) => {
            const seenIds = new Set(old.map((m) => m.id))
            const incoming = [res.user_message, res.assistant_message].filter(
              (m) => !seenIds.has(m.id)
            )
            return [...old, ...incoming]
          })
        } else {
          queryClient.invalidateQueries({ queryKey: convKeys.messages(convId) })
        }

        const latestUi = useUiStore.getState()
        latestUi.clearPendingAsk(convId)
        latestUi.clearFailedAsk(convId)

        return res
      } catch (err) {
        useUiStore.getState().setFailedAsk(convId, {
          tempId,
          query: cleanQuery,
          documentIds,
          allDocs,
          targetDocumentIds: cleanTargets,
          error: err.message || 'Yanıt alınamadı.',
          isRateLimit: isRateLimitError(err),
        })
        throw err
      }
    },
  })

  const ask = useCallback(
    (params) => {
      const targetKey = params.conversationId || '__new__'
      if (useUiStore.getState().pendingAsks[targetKey]) return
      if (!params.query?.trim()) return
      askMutation.mutate(params)
    },
    [askMutation]
  )

  const retry = useCallback(
    (conversationId) => {
      const key = conversationId || '__new__'
      const ui = useUiStore.getState()
      const failed = ui.failedAsks[key]
      if (!failed || ui.pendingAsks[key]) return

      ask({
        conversationId: conversationId || null,
        query: failed.query,
        documentIds: failed.documentIds || [],
        allDocs: Boolean(failed.allDocs),
        targetDocumentIds: failed.targetDocumentIds || null,
        searchMode: ui.searchMode,
        provider: ui.provider,
      })
    },
    [ask]
  )

  return { ask, retry }
}
