import { useEffect, useRef } from "react";
import { Loader2 } from "lucide-react";
import AssistantMessage from "./AssistantMessage";

export default function MessageList({
  messages,
  loading,
  error,
  activeSourceKey,
  onSelectSource,
}) {

  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages.length, loading, error])

  return (
    <div className="flex-1 overflow-y-auto px-7 py-4">
      <div className="max-w-3xl mx-auto flex flex-col gap-9 pb-8">
        {messages.map((msg) => {
          if (msg.role == 'user') {
            return (
              <div key={msg.id} className="flex justify-end">
                <div className="max-w-[82%] px-4 py-2.5 rounded-2xl bg-user-bubble border border-border/70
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