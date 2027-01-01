import { create } from 'zustand'
import { persist } from 'zustand/middleware'

let noticeTimerId = null

function shouldAutoCollapseSidebar() {
  return typeof window !== 'undefined' && window.innerWidth < 1100
}

const INITIAL_EPHEMERAL_STATE = {
  // Yeni sohbet (/) başlamadan önceki geçici belge kapsamı
  draftDocIds: [], // UUID[]
  draftAllDocs: false,

  // Sol panelde tıklandığında ilgili sohbetleri vurgulayan belge ID'si
  highlightedDocId: null, // UUID | null

  viewerOpen: false,
  viewerDocId: null,
  viewerMode: 'original', // 'original' | 'text'
  activeSourceKey: null, // { msgId, citeIndex } | null
  notice: null, // { text, tone } | null
  confirmDialog: null, // { title, message, confirmLabel, cancelLabel?, tone?, onConfirm } | null
  pendingAsks: {}, // Record<convId | '__new__', { tempId, query, targetDocumentIds, startedAt }>
  failedAsks: {}, // Record<convId | '__new__', { tempId, query, documentIds, allDocs, targetDocumentIds, error, isRateLimit }>
  uploadingFileName: null,
}

export const useUiStore = create(
  persist(
    (set) => ({
      // Kalıcı kullanıcı tercihleri (localStorage)
      sidebarCollapsed: false,
      searchMode: 'hybrid',
      provider: '',
      viewerWidth: 40,

      // Oturum içi geçici çalışma alanı durumları
      ...INITIAL_EPHEMERAL_STATE,

      // Sidebar & tercih aksiyonları
      toggleSidebar: () =>
        set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
      setSidebarCollapsed: (collapsed) => set({ sidebarCollapsed: collapsed }),
      setViewerWidth: (width) =>
        set({ viewerWidth: Math.min(64, Math.max(24, width)) }),
      setSearchMode: (searchMode) => set({ searchMode }),
      setProvider: (provider) => set({ provider }),

      // Sol panel belge vurgusu (bağlantılı sohbetleri belirginleştirir)
      toggleHighlightedDoc: (docId) =>
        set((state) => ({
          highlightedDocId: state.highlightedDocId === docId ? null : docId,
        })),
      clearHighlightedDoc: () => set({ highlightedDocId: null }),

      // Yeni sohbet (/) öncesi geçici belge seçimi
      addDraftDoc: (docId) =>
        set((state) => {
          if (!docId || docId === 'all') return state
          const nextIds = state.draftDocIds.includes(docId)
            ? state.draftDocIds
            : [...state.draftDocIds, docId]
          return {
            draftAllDocs: false,
            draftDocIds: nextIds,
            viewerDocId: docId,
            activeSourceKey: null,
          }
        }),

      toggleDraftDoc: (docId) =>
        set((state) => {
          if (!docId || docId === 'all') return state
          const exists = state.draftDocIds.includes(docId)
          const nextIds = exists
            ? state.draftDocIds.filter((id) => id !== docId)
            : [...state.draftDocIds, docId]
          return {
            draftAllDocs: false,
            draftDocIds: nextIds,
            viewerDocId: exists ? state.viewerDocId : docId,
            activeSourceKey: null,
          }
        }),

      removeDraftDoc: (docId) =>
        set((state) => ({
          draftDocIds: state.draftDocIds.filter((id) => id !== docId),
        })),

      setDraftAllDocs: () =>
        set({
          draftAllDocs: true,
          draftDocIds: [],
          activeSourceKey: null,
        }),

      clearDraftScope: () =>
        set({
          draftAllDocs: false,
          draftDocIds: [],
          activeSourceKey: null,
        }),

      // Kaynak paneli (DocumentViewer) aksiyonları
      openSource: (msgId, citeIndex, docId) =>
        set((state) => ({
          activeSourceKey: { msgId, citeIndex },
          viewerDocId: docId ?? state.viewerDocId,
          viewerMode: 'text',
          viewerOpen: true,
          sidebarCollapsed: shouldAutoCollapseSidebar()
            ? true
            : state.sidebarCollapsed,
        })),

      previewDoc: (docId) => {
        if (!docId || docId === 'all') return
        set((state) => ({
          viewerDocId: docId,
          viewerMode: 'original',
          activeSourceKey: null,
          viewerOpen: true,
          sidebarCollapsed: shouldAutoCollapseSidebar()
            ? true
            : state.sidebarCollapsed,
        }))
      },

      toggleViewer: () =>
        set((state) => {
          const nextOpen = !state.viewerOpen
          return {
            viewerOpen: nextOpen,
            sidebarCollapsed:
              nextOpen && shouldAutoCollapseSidebar()
                ? true
                : state.sidebarCollapsed,
          }
        }),

      closeViewer: () => set({ viewerOpen: false }),
      setViewerMode: (viewerMode) => set({ viewerMode }),

      // Bildirim çubuğu aksiyonları (çakışmasız otomatik kapanma)
      showNotice: (text, tone = 'info') => {
        if (noticeTimerId !== null) {
          clearTimeout(noticeTimerId)
          noticeTimerId = null
        }
        set({ notice: { text, tone } })
        noticeTimerId = setTimeout(() => {
          noticeTimerId = null
          set({ notice: null })
        }, 5000)
      },

      clearNotice: () => {
        if (noticeTimerId !== null) {
          clearTimeout(noticeTimerId)
          noticeTimerId = null
        }
        set({ notice: null })
      },

      // Konsept A onay modalı
      openConfirm: (config) => set({ confirmDialog: config }),
      closeConfirm: () => set({ confirmDialog: null }),

      // Dosya yükleme göstergesi
      setUploadingFileName: (uploadingFileName) => set({ uploadingFileName }),

      // Sohbete özel arka plan yanıt ve hata takibi
      setPendingAsk: (convId, entry) =>
        set((state) => {
          const nextFailed = { ...state.failedAsks }
          delete nextFailed[convId]
          return {
            pendingAsks: { ...state.pendingAsks, [convId]: entry },
            failedAsks: nextFailed,
          }
        }),

      updatePendingAsk: (convId, patch) =>
        set((state) => {
          const current = state.pendingAsks[convId]
          if (!current) return state
          return {
            pendingAsks: {
              ...state.pendingAsks,
              [convId]: { ...current, ...patch },
            },
          }
        }),

      appendPendingToken: (convId, delta) =>
        set((state) => {
          const current = state.pendingAsks[convId]
          if (!current || !delta) return state
          return {
            pendingAsks: {
              ...state.pendingAsks,
              [convId]: {
                ...current,
                streamText: (current.streamText || '') + delta,
              },
            },
          }
        }),

      clearPendingAsk: (convId) =>
        set((state) => {
          if (!(convId in state.pendingAsks)) return state
          const nextPending = { ...state.pendingAsks }
          delete nextPending[convId]
          return { pendingAsks: nextPending }
        }),

      setFailedAsk: (convId, entry) =>
        set((state) => {
          const nextPending = { ...state.pendingAsks }
          delete nextPending[convId]
          return {
            pendingAsks: nextPending,
            failedAsks: { ...state.failedAsks, [convId]: entry },
          }
        }),

      clearFailedAsk: (convId) =>
        set((state) => {
          if (!(convId in state.failedAsks)) return state
          const nextFailed = { ...state.failedAsks }
          delete nextFailed[convId]
          return { failedAsks: nextFailed }
        }),

      // Rota geçişlerinde viewer ve kaynak sıfırlaması
      syncForConversationRoute: (primaryDocId = null) =>
        set({
          viewerOpen: false,
          activeSourceKey: null,
          viewerDocId: primaryDocId || null,
        }),

      prepareNewChat: (presetDocId = null) =>
        set((state) => {
          const nextFailed = { ...state.failedAsks }
          delete nextFailed.__new__
          if (presetDocId === 'all') {
            return {
              draftAllDocs: true,
              draftDocIds: [],
              viewerOpen: false,
              viewerDocId: null,
              activeSourceKey: null,
              failedAsks: nextFailed,
            }
          }
          return {
            draftAllDocs: false,
            draftDocIds: presetDocId ? [presetDocId] : [],
            viewerOpen: false,
            viewerDocId: presetDocId || null,
            activeSourceKey: null,
            failedAsks: nextFailed,
          }
        }),

      clearDocReferences: (docId) =>
        set((state) => {
          const isViewerTarget = state.viewerDocId === docId
          return {
            draftDocIds: state.draftDocIds.filter((id) => id !== docId),
            highlightedDocId:
              state.highlightedDocId === docId ? null : state.highlightedDocId,
            viewerDocId: isViewerTarget ? null : state.viewerDocId,
            viewerOpen: isViewerTarget ? false : state.viewerOpen,
            activeSourceKey: isViewerTarget ? null : state.activeSourceKey,
          }
        }),

      resetAll: () => {
        if (noticeTimerId !== null) {
          clearTimeout(noticeTimerId)
          noticeTimerId = null
        }
        set({ ...INITIAL_EPHEMERAL_STATE })
      },
    }),
    {
      name: 'docrag-ui-prefs',
      partialize: (state) => ({
        sidebarCollapsed: state.sidebarCollapsed,
        searchMode: state.searchMode,
        provider: state.provider,
        viewerWidth: state.viewerWidth,
      }),
    }
  )
)
