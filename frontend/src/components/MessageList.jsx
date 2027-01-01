import { useEffect, useRef } from 'react'
import { useParams } from 'react-router-dom'
import { AlertTriangle, Loader2, RotateCcw, X } from 'lucide-react'
import { useUiStore } from '../stores/useUiStore.js'
import AssistantMessage from './AssistantMessage.jsx'

export default function MessageList({
  messages,
  pendingAsk,
  failedAsk,
  error,
  onRetry,
}) {
  const { conversationId } = useParams()
  const clearFailedAsk = useUiStore((s) => s.clearFailedAsk)
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages.length, pendingAsk?.tempId, failedAsk?.tempId, error])

  useEffect(() => {
    if (pendingAsk?.streamText) {
      bottomRef.current?.scrollIntoView({ behavior: 'auto' })
    }
  }, [pendingAsk?.streamText])

  const convKey = conversationId || '__new__'

  return (
    <div className="flex-1 px-7 py-4">
      <div className="max-w-3xl mx-auto flex flex-col gap-9 pb-8">
        {messages.map((msg) => {
          if (msg.role === 'user') {
            return (
              <div key={msg.id} className="flex justify-end">
                <div className="max-w-[82%] px-4 py-2.5 rounded-2xl bg-user-bubble border border-border/70 text-ink text-[14.5px] leading-relaxed whitespace-pre-wrap">
                  {msg.text}
                </div>
              </div>
            )
          }

          return <AssistantMessage key={msg.id} message={msg} />
        })}

        {/* Arka planda yanıtı beklenen iyimser kullanıcı sorusu + canlı akan yanıt */}
        {pendingAsk && (
          <>
            <div key={pendingAsk.tempId} className="flex justify-end">
              <div className="max-w-[82%] px-4 py-2.5 rounded-2xl bg-user-bubble border border-border/70 text-ink text-[14.5px] leading-relaxed whitespace-pre-wrap">
                {pendingAsk.query}
              </div>
            </div>

            {pendingAsk.streamText ? (
              <AssistantMessage
                message={{
                  id: `stream-${pendingAsk.tempId}`,
                  role: 'assistant',
                  answer: pendingAsk.streamText,
                  provider: pendingAsk.streamProvider || null,
                  model: pendingAsk.streamModel || null,
                  searchMode: pendingAsk.streamSearchMode || 'hybrid',
                  sources: pendingAsk.streamSources || [],
                }}
                isStreaming
              />
            ) : (
              <div className="flex items-center gap-2 text-[13px] text-muted">
                <Loader2 className="size-3.5 animate-spin text-accent" />
                <span>
                  {pendingAsk.statusText ||
                    'Kaynaklar taranıyor ve cevap hazırlanıyor...'}
                </span>
              </div>
            )}
          </>
        )}

        {/* Limit/sağlayıcı hatası alan son (veya ilk) soru + yalnızca onun için Tekrar Dene */}
        {!pendingAsk && failedAsk && (
          <div className="flex flex-col gap-4">
            <div key={failedAsk.tempId} className="flex justify-end">
              <div className="max-w-[82%] px-4 py-2.5 rounded-2xl bg-user-bubble border border-border/70 text-ink text-[14.5px] leading-relaxed whitespace-pre-wrap">
                {failedAsk.query}
              </div>
            </div>

            <div
              className={`rounded-2xl border px-4 py-3.5 text-[13px] leading-relaxed ${
                failedAsk.isRateLimit
                  ? 'bg-[#fbf4e6] border-[#e6cda1] text-[#6d4511]'
                  : 'bg-danger-soft border-danger/20 text-danger'
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-2.5 min-w-0">
                  <AlertTriangle className="size-4 shrink-0 mt-0.5 opacity-85" />
                  <div className="min-w-0 space-y-1">
                    <p className="font-medium">
                      {failedAsk.isRateLimit
                        ? 'Model istek limiti (RPM/RPD) dolmuş görünüyor.'
                        : 'Yanıt üretilirken bir hata oluştu.'}
                    </p>
                    <p className="text-[12.5px] opacity-90 break-words">
                      {failedAsk.isRateLimit
                        ? 'Aşağıdaki model seçicisinden farklı bir sağlayıcıya geçip ya da kısa bir süre bekleyip tekrar deneyebilirsin.'
                        : failedAsk.error}
                    </p>
                    {failedAsk.isRateLimit && failedAsk.error && (
                      <p className="text-[11.5px] font-mono opacity-75 break-words pt-0.5">
                        {failedAsk.error}
                      </p>
                    )}
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => clearFailedAsk(convKey)}
                  title="Uyarıyı kapat"
                  aria-label="Uyarıyı kapat"
                  className="p-1 rounded-lg hover:bg-black/5 transition-colors cursor-pointer shrink-0"
                >
                  <X className="size-3.5" />
                </button>
              </div>

              <div className="mt-3 pl-6.5 flex items-center gap-2">
                <button
                  type="button"
                  onClick={onRetry}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[12px] font-medium transition-colors cursor-pointer ${
                    failedAsk.isRateLimit
                      ? 'bg-[#7c4d0f] hover:bg-[#663e0b] text-on-accent'
                      : 'bg-danger hover:bg-danger/90 text-on-accent'
                  }`}
                >
                  <RotateCcw className="size-3.5" />
                  <span>Tekrar dene</span>
                </button>
              </div>
            </div>
          </div>
        )}

        {error && (
          <div className="flex items-center gap-2 text-[13px] text-danger leading-relaxed rounded-xl bg-danger-soft px-4 py-3">
            {error}
          </div>
        )}

        <div ref={bottomRef} />
      </div>
    </div>
  )
}
