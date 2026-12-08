import Link from "next/link";

export function AppHeader() {
  return (
    <header className="sticky top-0 z-40 bg-background">
      <div className="page-shell flex items-end justify-between gap-6 pb-3 pt-4">
        <Link href="/" className="group flex items-baseline gap-3" aria-label="StoryLens 首页">
          <span className="font-display text-[2rem] font-semibold leading-none tracking-tight">
            StoryLens
          </span>
          <span className="hidden font-serif text-sm text-muted sm:inline">阅读室</span>
        </Link>
        <span className="pb-1 font-serif text-sm text-muted">证据可回溯</span>
      </div>
      <div className="h-[3px] bg-foreground" />
      <div className="h-1 bg-background" />
      <div className="h-px bg-foreground" />
    </header>
  );
}
