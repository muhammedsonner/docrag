import { useEffect, useRef, useState } from "react";
import { Loader2, Upload, X } from "lucide-react";

const LARGE_FILE_BYTES = 25 * 1024 * 1024

function formatFileSize(bytes) {
  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  }
  return `${Math.max(1, Math.round(bytes / 1024))} KB`
}

export default function UploadModal({ isOpen, onClose, onUpload }) {
  const [file, setFile] = useState(null)
  const [title, setTitle] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)
  const fileInputRef = useRef(null)

  useEffect(() => {
    if (!isOpen) return
    const handleKey = (e) => {
      if (e.key === 'Escape' && !submitting) onClose()
    }

    window.addEventListener('keydown', handleKey)

    return () => window.removeEventListener('keydown', handleKey)
  }, [isOpen, submitting, onClose])

  if (!isOpen) return null

  const resetAndClose = () => {
    if (submitting) return
    setFile(null)
    setTitle('')
    setError(null)
    onClose()
  }

  const handleSubmit = async (e) => {
    e.preventDefault()

    if (!file) {
      setError('Lütfen bir .docx veya .pdf dosyası seç.')
      return
    }

    setSubmitting(true)
    setError(null)

    try {
      await onUpload(file, title)
      setFile(null)
      setTitle('')
      onClose()
    } catch (err) {
      setError(err.message || 'Belge yüklenirken bir hata oluştu.')
    } finally {
      setSubmitting(false)
    }
  }

  const isLargeFile = file && file.size > LARGE_FILE_BYTES

  return (
    <div
      onClick={resetAndClose}
      className="fixed inset-0 z-50 bg-ink/25 backdrop-blur-[1px] flex items-center justify-center p-4"
    >

      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md rounded-2xl bg-surface border border-border p-6 shadow-[0_12px_40px_rgba(30,28,24,0.12)]"
      >

        <div className="flex items-center justify-between mb-5">

          <h2 className="font-display text-xl font-normal text-ink">
            Belge yükle
          </h2>

          <button
            type="button"
            onClick={resetAndClose}
            disabled={submitting}
            aria-label="Kapat"
            className="p-1.5 rounded-lg text-muted hover:text-ink 
            hover:bg-sidebar transition-colors cursor-pointer disabled:opacity-40"
          >
            <X className="size-4" />
          </button>

        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Dosya seçici */}
          <div>
            <input
              ref={fileInputRef}
              type="file"
              accept=".docx, .pdf"
              onChange={(e) => {
                setFile(e.target.files?.[0] || null)
                setError(null)
              }}
              className="hidden"
            />

            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={submitting}
              className="w-full rounded-xl border border-dashed border-border-hover
              hover:border-accent/60 bg-bg/60 px-4 py-5 flex flex-col items-center
              gap-1.5 text-center transition-colors cursor-pointer disabled:opacity-60"
            >
              <Upload className="size-4 text-accent" />
              <span className="text-[13px] font-medium text-ink">
                {file ? file.name : 'Dosya seç (.docx veya .pdf)'}
              </span>

              <span className="text-[11.5px] text-muted">
                {file
                  ? `${formatFileSize(file.size)} · değiştirmek için tıkla`
                  : 'Metin parçalanır ve yerel olarak indekslenir'}
              </span>
            </button>

            {isLargeFile && (
              <p className="mt-2 rounded-lg bg-sidebar px-3 py-2 text-[11.5px] text-ink-soft leading-relaxed">
                Bu dosya oldukça büyük ({formatFileSize(file.size)}). CPU üzerinde ayrıştırma ve embed işlemi uzun sürebilir.
              </p>
            )}
          </div>

          {/* Opsiyonel başlık */}
          <div>
            <label
              htmlFor="doc-title"
              className="block text-[12px] font-medium text-ink-soft mb-1.5"
            >
              Belge başlığı <span className="text-muted font-normal">(opsiyonel)</span>
            </label>
            <input
              id='doc-title'
              type='text'
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              disabled={submitting}
              placeholder="Boş bırakırsanız dosya adı kullanılır"
              className="w-full rounded-lg border border-border bg-paper px-3 py-2
              text-[13.5px] text-ink outline-none 
              focus:border-accent/60 transition-colors disabled:opacity-60"
            />
          </div>

          {error && (
            <div className="rounded-lg bg-danger-soft px-3 py-2 text-[12.5px] text-danger">
              {error}
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={resetAndClose}
              disabled={submitting}
              className="px-3.5 py-2 rounded-lg text-[13px] text-ink-soft
              hover:bg-sidebar transition-colors cursor-pointer disabled:opacity-40"
            >
              Vazgeç
            </button>

            <button
              type="submit"
              disabled={submitting || !file}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-accent 
              hover:bg-accent-hover text-on-accent text-[13px] font-medium transition-colors 
              cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed"
            >
              {submitting && <Loader2 className="size-3.5 animate-spin" />}
              {submitting ? 'İndeksleniyor...' : 'Yükle'}
            </button>
          </div>

        </form>

      </div>

    </div>
  )

}