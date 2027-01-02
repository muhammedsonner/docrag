import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  addDocumentsToConversation,
  deleteDocument,
  getDocumentChunks,
  listDocuments,
  renameDocument,
  uploadDocument,
} from '../api/docrag.js'
import { useUiStore } from '../stores/useUiStore.js'
import { convKeys, getConversationDocIds } from './useConversations.js'

export const MAX_UPLOAD_MB = Number(import.meta.env.VITE_MAX_UPLOAD_MB || 25)

export const docKeys = {
  all: ['documents'],
  chunks: (id) => ['document-chunks', id],
}

export function useDocuments(enabled = true) {
  return useQuery({
    queryKey: docKeys.all,
    queryFn: ({ signal }) => listDocuments({ signal }),
    enabled,
  })
}

export function useDocumentChunks(docId, enabled = true) {
  return useQuery({
    queryKey: docKeys.chunks(docId),
    queryFn: ({ signal }) => getDocumentChunks(docId, { signal }),
    enabled: Boolean(docId) && enabled,
    staleTime: 5 * 60_000,
  })
}

export function useUploadDocument() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: async ({ file, title = '' }) => {
      const lower = file.name.toLowerCase()
      if (!lower.endsWith('.pdf') && !lower.endsWith('.docx')) {
        throw new Error('Yalnızca .pdf ve .docx dosyaları yüklenebilir.')
      }
      const maxBytes = MAX_UPLOAD_MB * 1024 * 1024
      if (file.size > maxBytes) {
        const sizeMb = (file.size / (1024 * 1024)).toFixed(1)
        throw new Error(
          `"${file.name}" (${sizeMb} MB) çok büyük. En fazla ${MAX_UPLOAD_MB} MB boyutunda dosya yüklenebilir.`
        )
      }
      return uploadDocument(file, title)
    },
    onMutate: ({ file }) => {
      useUiStore.getState().setUploadingFileName(file.name)
    },
    onSuccess: async (res, variables) => {
      await queryClient.invalidateQueries({ queryKey: docKeys.all })
      const ui = useUiStore.getState()

      if (variables?.conversationId) {
        try {
          const updated = await addDocumentsToConversation(
            variables.conversationId,
            [res.document_id]
          )
          queryClient.setQueryData(convKeys.all, (old = []) =>
            old.map((c) => (c.id === updated.id ? updated : c))
          )
          const docCount = getConversationDocIds(updated).length
          const karmaNote =
            docCount > 1 ? ` (${docCount} belge · karma arama aktif)` : ''
          if (res.already_exists) {
            ui.showNotice(
              `"${res.title}" zaten kayıtlıydı, mevcut sohbete eklendi${karmaNote}.`,
              'warn'
            )
          } else {
            ui.showNotice(
              `"${res.title}" yüklendi ve sohbete eklendi${karmaNote}.`,
              'info'
            )
          }
          return
        } catch {
          // Sohbete bağlanamazsa en azından belge yükleme bilgisini göster
        }
      } else {
        ui.addDraftDoc(res.document_id)
      }

      if (res.already_exists) {
        ui.showNotice(
          `"${res.title}" zaten sistemde kayıtlı, mevcut belge seçildi.`,
          'warn'
        )
      } else {
        ui.showNotice(
          `"${res.title}" yüklendi (${res.chunk_count} parça).`,
          'info'
        )
      }
    },
    onError: (err) => {
      useUiStore
        .getState()
        .showNotice(err.message || 'Belge yüklenirken hata oluştu.', 'error')
    },
    onSettled: () => {
      useUiStore.getState().setUploadingFileName(null)
    },
  })
}

export function useRenameDocument() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ docId, title }) => renameDocument(docId, title),
    onSuccess: (updated) => {
      queryClient.setQueryData(docKeys.all, (old = []) =>
        old.map((d) => (d.id === updated.id ? updated : d))
      )
      useUiStore
        .getState()
        .showNotice(`Belge adı "${updated.title}" olarak güncellendi.`, 'info')
    },
    onError: (err) => {
      useUiStore
        .getState()
        .showNotice(err.message || 'Belge adı güncellenemedi.', 'error')
    },
  })
}

export function useDeleteDocument() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (docId) => deleteDocument(docId),
    onSuccess: (_data, docId) => {
      queryClient.setQueryData(docKeys.all, (old = []) =>
        old.filter((d) => d.id !== docId)
      )
      // PostgreSQL ON DELETE CASCADE / SET NULL ile uyumlu önbellek temizliği
      queryClient.setQueryData(convKeys.all, (old = []) =>
        old.map((c) => {
          const nextIds = getConversationDocIds(c).filter((id) => id !== docId)
          return {
            ...c,
            document_id: c.document_id === docId ? nextIds[0] ?? null : c.document_id,
            document_ids: nextIds,
          }
        })
      )
      queryClient.removeQueries({ queryKey: docKeys.chunks(docId) })
      useUiStore.getState().clearDocReferences(docId)
      useUiStore.getState().showNotice('Belge silindi.', 'info')
    },
    onError: (err) => {
      useUiStore
        .getState()
        .showNotice(`Belge silinemedi: ${err.message}`, 'error')
    },
  })
}
