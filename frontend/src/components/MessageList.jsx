import { useEffect, useRef } from "react";
import { Loader2 } from "lucide-react";
import AssistantMessage from "./AssistantMessage";

const STARTER_PROMPTS = [
  'Bu belgenin temel amacı nedir?',
  'Öne çıkan kararları veya bulguları özetler misin?',
  'Görev dağılımı veya sorumlular kimler?'
]

export default function MessageList({
  messages,
  loading,
  error,
  hasDocuments,
  activeSourceKey,
  onSelectSource,
  onPickPrompt
}) {

  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages.length, loading, error])

  if (messages.length == 0 && !loading && !error) {
    return (
      <div className="flex-1 overflow-y-auto px-7 flex items-center justify-center">
        <div className="max-w-md w-full text-center space-y-5">
          <div className="space-y-2">
            <h3 className="font-display text-2xl font-normal text-ink">
              Belgelerinle konuş
            </h3>
            <p className="text-[13.5px] text-muted leading-relaxed">
              {hasDocuments
                ? 'Yüklü belgeler hakkında bir soru sor; cevaplar doğrudan ilgili kaynaklara dayandırılsın.'
                : 'Başlamak için sol panelden bir .docx veya .pdf belgesi yükle.'
              }
            </p>
          </div>

          {hasDocuments && (
            <div className="flex flex-col gap-2 pt-1">
              {STARTER_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => onPickPrompt(prompt)}
                  className="px-3.5 py-2.5 rounded-xl bg-surface border border-border
                  hover:border-border-hover text-[13px] text-ink-soft hover:text-ink
                  transition-colors cursor-pointer text-left"
                >
                  {prompt}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="flex-1 overflow-y-auto px-7 py-3">
      <div className="max-w-xl mx-auto flex flex-col gap-8 pb-6">
        {messages.map((msg) => {
          if (msg.role == 'user') {
            return (
              <div key={msg.id} className="flex justify-end">
                <div className="max-w-[85%] px-4 py-2.5 rounded-2xl bg-user-bubble 
                text-ink text-[14.5px] leading-relaxed whitespace-pre-wrap">
                  {msg.text}
                </div>
              </div>
            )
          }

          return (
            <AssistantMessage
              key={msg.id}
              message={msg}
              activeSourceKey={activeSourceKey}
              onSelectSource={onSelectSource}
            />
          )

        })}

        {loading && (
          <div className="flex items-center gap-2 text-[13px] text-muted">
            <Loader2 className="size-3.5 animate-spin text-accent" />
            <span>Kaynaklar taranıyor ve cevap hazırlanıyor...</span>
          </div>
        )}

        {error && (
          <div className="flex items-center gap-2 text-[13px] text-danger leading-relaxed rounded-xl bg-danger-soft px-4 py-3">
            {error}
          </div>
        )}
        <div ref={bottomRef}></div>
      </div>

    </div>
  )

}