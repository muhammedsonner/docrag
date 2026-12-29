import { PanelLeftOpen, PanelRightClose, PanelRightOpen } from "lucide-react";

export default function ChatHeader({
  title,
  sidebarOpen,
  onOpenSidebar,
  viewerOpen,
  onToggleViewer
}) {
  return (
    <header className="px-7 pt-5 pb-3 shrink-0 flex-items-center justify-between gap-3">

      <div className="flex items-center gap-2 min-w-0">

        {!sidebarOpen && (

          <button
            type="button"
            onClick={onOpenSidebar}
            title="Sol paneli aç"
            aria-label="Sol paneli aç"
            className="p-1.5 rounded-lg text-ink-soft hover:bg-border/60
            transition-colors cursor-pointer shrink-0"
          >
            <PanelLeftOpen className="size-4 opacity-75" />
          </button>
        )}

        <h2 className="font-display text-lg font-normal text-ink truncate">
          {title}
        </h2>

      </div>

      <button
        type="button"
        onClick={onToggleViewer}
        title={viewerOpen ? 'Belge panelini gizler' : 'Belge panelini aç'}
        className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[12px] text-ink-soft
        hover:bg-border/60 transition-colors cursor-pointer shrink-0"
      >
        {viewerOpen ? (
          <PanelRightClose className="size-44 opacity-75" />
        ) : (
          <PanelRightOpen className="size-4 opacity-75" />
        )}
        <span>{viewerOpen ? 'Gizle' : 'Kaynak paneli'}</span>

      </button>

    </header>

  )
}