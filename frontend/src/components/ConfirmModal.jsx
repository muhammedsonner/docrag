import { useEffect, useState } from 'react'
import { AlertTriangle, Loader2, X } from 'lucide-react'
import { useUiStore } from '../stores/useUiStore.js'

export default function ConfirmModal() {
  const confirmDialog = useUiStore((s) => s.confirmDialog)
  const closeConfirm = useUiStore((s) => s.closeConfirm)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!confirmDialog) return

    const handleKeyDown = (e) => {
      if (e.key === 'Escape' && !submitting) {
        closeConfirm()
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [confirmDialog, submitting, closeConfirm])

  if (!confirmDialog) return null

  const isDanger = (confirmDialog.tone || 'danger') === 'danger'

  const handleConfirm = async () => {
    if (submitting) return
    setSubmitting(true)
    try {
      await confirmDialog.onConfirm?.()
      closeConfirm()
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-modal-title"
      onClick={() => {
        if (!submitting) closeConfirm()
      }}
      className="fixed inset-0 z-50 flex items-center justify-center px-4 bg-ink/30 backdrop-blur-[2px] animate-[fadeIn_120ms_ease-out]"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-[400px] rounded-2xl bg-surface border border-border p-6 shadow-[0_18px_48px_rgba(30,28,24,0.16)] space-y-4"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3 min-w-0">
            <div
              className={`size-9 rounded-xl flex items-center justify-center shrink-0 mt-0.5 ${
                isDanger
                  ? 'bg-danger-soft text-danger'
                  : 'bg-accent-soft text-accent'
              }`}
            >
              <AlertTriangle className="size-4.5" />
            </div>

            <div className="min-w-0 space-y-1">
              <h3
                id="confirm-modal-title"
                className="font-display text-[19px] font-normal text-ink leading-snug"
              >
                {confirmDialog.title}
              </h3>
              <p className="text-[13px] text-ink-soft leading-relaxed break-words">
                {confirmDialog.message}
              </p>
            </div>
          </div>

          <button
            type="button"
            disabled={submitting}
            onClick={closeConfirm}
            aria-label="Kapat"
            className="p-1 rounded-lg text-muted hover:text-ink hover:bg-sidebar transition-colors cursor-pointer disabled:opacity-40 shrink-0"
          >
            <X className="size-4" />
          </button>
        </div>

        <div className="flex items-center justify-end gap-2 pt-1">
          <button
            type="button"
            disabled={submitting}
            onClick={closeConfirm}
            className="px-3.5 py-2 rounded-xl border border-border bg-paper hover:bg-sidebar text-[13px] font-medium text-ink-soft hover:text-ink transition-colors cursor-pointer disabled:opacity-45"
          >
            {confirmDialog.cancelLabel || 'Vazgeç'}
          </button>

          <button
            type="button"
            disabled={submitting}
            onClick={handleConfirm}
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-[13px] font-medium transition-colors cursor-pointer disabled:opacity-55 ${
              isDanger
                ? 'bg-danger hover:bg-danger/90 text-on-accent'
                : 'bg-accent hover:bg-accent-hover text-on-accent'
            }`}
          >
            {submitting && <Loader2 className="size-3.5 animate-spin" />}
            <span>{confirmDialog.confirmLabel || 'Sil'}</span>
          </button>
        </div>
      </div>
    </div>
  )
}
