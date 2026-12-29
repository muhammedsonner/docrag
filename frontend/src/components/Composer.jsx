import { ArrowUp, Loader2 } from "lucide-react";

export default function Composer({
  value,
  onChange,
  onSubmit,
  disabled,
  searchMode,
  onSearchModeChange,
  provider,
  onProviderChange
}) {
  const canSend = value.trim().length > 0 && !disabled

  const handleKeyDown = (e) => {
    if (e.key == 'Enter' && !e.shiftKey) {
      e.preventDefault()
      if (canSend) onSubmit()
    }
  }

  return (
    <div className="px-7 pb-5 pt-2 shrink-0">

      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (canSend) onSubmit()
        }}
        className='max-w-xl mx-auto rounded-2xl bg-surface border border-border px-4 pt-3 pb-2
        shadow-[0_2px_14px_rgba(27,27,24,0.045)] focus-within:border-border-hover transition-colors'
      >
        <textarea
          rows={2}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={disabled}
          placeholder="Belgeler hakkında bir soru sor..."
          className="w-full resize-none bg-transparent text-[14.5px] leading-relaxed text-ink
          outline-none placeholder:text-muted/80 disabled:opacity-60"
        />

        <div className="flex items-center justify-between gap-2 mt-1 pt-1">

          <div className="flex items-center gap-1.5 flex-wrap">

            <select
              value={searchMode}
              onChange={(e) => onSearchModeChange(e.target.value)}
              disabled={disabled}
              aria-label="Arama modu"
              className="text-[12px] px-2 py-1 rounded-md bg-transparent text-ink-soft 
              hover:bg-sidebar outline-none cursor-pointer transition-colors disabled:opacity-50"
            >

              <option value="hybrid" >Hibrit arama</option>
              <option value="vector" >Vektör arama</option>

            </select>

            <select
              value={provider}
              onChange={(e) => onProviderChange(e.target.value)}
              disabled={disabled}
              aria-label="LLM sağlayıcısı"
              className="text-[12px] px-2 py-1 rounded-md bg-transparent text-ink-soft
              hover:bg-sidebar outline-none cursor-pointer transition-colors disabled:opacity-50"
            >
              <option value="">Otomatik model</option>
              <option value="gemini">Gemini</option>
              <option value="groq">Groq</option>
              <option value="openrouter">OpenRouter</option>

            </select>

          </div>

          <button
            type="submit"
            disabled={!canSend}
            aria-label="Gönder"
            className={`size-8 rounded-full flex items-center justify-center shrink-0 transition-colors
              ${canSend
                ? 'bg-accent hover:bg-accent-hover text-on-accent cursor-pointer'
                : 'bg-border text-muted cursor-not-allowed'
              }`}
          >
            {disabled ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <ArrowUp className="size-4" />
            )}

          </button>

        </div>

      </form>

    </div>

  )

}