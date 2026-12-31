import { useState } from "react";
import { Loader2 } from 'lucide-react'
import { login, register } from "../api/docrag";

export default function AuthPage({ onSuccess }) {
  const [mode, setMode] = useState('login') // 'login' | 'register' 

  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)

  const switchMode = (nextMode) => {
    setMode(nextMode)
    setError(null)
  }

  const handleSubmit = async (e) => {
    e.preventDefault()

    if (submitting) return

    setError(null)
    setSubmitting(true)

    try {
      const user =
        mode == 'register'
          ? await register({ email: email.trim(), fullName: fullName.trim(), password })
          : await login({ email: email.trim(), password })

      onSuccess(user)
    } catch (err) {
      setError(err.message || 'İşlem başarısız oldu.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-bg text-ink px-4">

      <div className="w-full max-w-95 rounded-2xl bg-surface border border-border p-7 shadow-[0_8px_30px_rgba(30,28,24,0.05)]">
        {/* Marka */}
        <div className="text-center mb-6">
          <h1 className="font-display text-3xl font-normal tracking-tight text-accent">
            docrag
          </h1>
          <p className="mt-1.5 text-[13px] text-muted">
            Belgelerinle kaynak odaklı konuş
          </p>
        </div>

        {/* Sekme geçişi */}
        <div className="grid grid-cols-2 rounded-xl bg-sidebar p-1 mb-5 text-[13px]">
          <button
            type="button"
            onClick={() => switchMode('login')}
            className={`py-1.5 rounded-lg transition-colors cursor-pointer
              ${mode == 'login'
                ? 'bg-paper text-ink font-medium shadow-xs'
                : 'text-muted hover:text-ink'
              }`}
          >
            Giriş yap
          </button>

          <button
            type="button"
            onClick={() => switchMode('register')}
            className={`py-1.5 rounded-lg transition-colors cursor-pointer
              ${mode == 'register'
                ? 'bg-paper text-ink font-medium shadow-xs'
                : 'text-muted hover:text-ink'
              }`}
          >
            Kayıt ol
          </button>

        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode == 'register' && (
            <div>
              <label className="block text-[12px] font-medium text-ink-soft mb-1">Ad soyad</label>
              <input
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Ad Soyad"
                className="w-full rounded-xl bg-paper border border-border px-3.5 py-2.5 text-[13.5px] text-ink
                  placeholder:text-muted/70 outline-none focus:border-accent transition-colors"
              />
            </div>
          )}

          <div>
            <label className="block text-[12px] font-medium text-ink-soft mb-1">E-posta</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="ornek@eposta.com"
              className="w-full rounded-xl bg-paper border border-border px-3.5 py-2.5 text-[13.5px] text-ink
                placeholder:text-muted/70 outline-none focus:border-accent transition-colors"
            />
          </div>

          <div>
            <label className="block text-[12px] font-medium text-ink-soft mb-1">Parola</label>
            <input
              type="password"
              required
              minLength={mode == 'register' ? 6 : 1}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={mode == 'register' ? 'En az 6 karakter' : '******'}
              className="w-full rounded-xl bg-paper border border-border px-3.5 py-2.5 text-[13.5px] text-ink
                placeholder:text-muted/70 outline-none focus:border-accent transition-colors"
            />

          </div>

          {error && (
            <div className="rounded-xl bg-danger-soft px-3.5 py-2.5 text-[12.5px] text-danger">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full mt-1 flex items-center justify-center gap-2 rounded-xl bg-accent hover:bg-accent-hover
              text-on-accent py-2.5 text-[13.5px] font-medium transition-colors cursor-pointer disabled:opacity-60"
          >
            {submitting && <Loader2 className="size-4 animate-spin" />}
            {mode == 'register' ? 'Hesap oluştur' : 'Giriş yap'}
          </button>

        </form>

      </div>

    </div >
  )

}