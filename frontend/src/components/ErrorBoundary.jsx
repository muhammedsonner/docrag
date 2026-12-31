import { Component } from 'react'
import { AlertTriangle, RotateCcw } from 'lucide-react'

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false, error: null }
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error }
  }

  componentDidCatch(error, info) {
    console.error('Uygulama hata sınırı yakaladı:', error, info)
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null })
  }

  render() {
    if (!this.state.hasError) {
      return this.props.children
    }

    return (
      <div className="min-h-screen flex items-center justify-center bg-bg text-ink px-4">
        <div className="w-full max-w-md rounded-2xl bg-surface border border-border p-7 shadow-[0_8px_30px_rgba(30,28,24,0.06)] space-y-4 text-center">
          <div className="mx-auto size-11 rounded-xl bg-danger-soft text-danger flex items-center justify-center">
            <AlertTriangle className="size-5" />
          </div>

          <div className="space-y-1.5">
            <h1 className="font-display text-2xl font-normal text-ink">
              Beklenmeyen bir hata oluştu
            </h1>
            <p className="text-[13px] text-muted leading-relaxed">
              Arayüz bileşenlerinden biri beklenmedik biçimde durdu. Verilerin
              güvende; tekrar deneyebilir veya sayfayı yenileyebilirsin.
            </p>
          </div>

          {this.state.error?.message && (
            <p className="rounded-xl bg-sidebar/80 border border-border px-3 py-2 text-[11.5px] font-mono text-ink-soft break-words">
              {this.state.error.message}
            </p>
          )}

          <div className="flex items-center justify-center gap-2.5 pt-1">
            <button
              type="button"
              onClick={this.handleReset}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-border bg-paper hover:bg-sidebar text-[13px] font-medium text-ink transition-colors cursor-pointer"
            >
              <RotateCcw className="size-3.5" />
              <span>Tekrar dene</span>
            </button>

            <button
              type="button"
              onClick={() => window.location.reload()}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-accent hover:bg-accent-hover text-on-accent text-[13px] font-medium transition-colors cursor-pointer"
            >
              <span>Sayfayı yenile</span>
            </button>
          </div>
        </div>
      </div>
    )
  }
}
