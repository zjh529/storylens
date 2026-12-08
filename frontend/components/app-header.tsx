import Link from "next/link";
import { BookOpenText, ShieldCheck } from "lucide-react";

export function AppHeader() {
  return (
    <header className="sticky top-0 z-40 border-b bg-background/90 backdrop-blur-lg">
      <div className="page-shell flex h-16 items-center justify-between">
        <Link href="/" className="group flex items-center gap-3" aria-label="StoryLens 首页">
          <span className="grid size-9 place-items-center rounded-lg bg-primary text-primary-foreground shadow-sm">
            <BookOpenText className="size-5" />
          </span>
          <span>
            <span className="block font-serif text-lg font-bold leading-none tracking-tight">
              StoryLens
            </span>
            <span className="mt-1 hidden text-[10px] font-semibold uppercase tracking-[0.18em] text-muted sm:block">
              Literary Decomposition
            </span>
          </span>
        </Link>
        <span className="flex items-center gap-2 text-xs font-semibold text-muted">
          <ShieldCheck className="size-4 text-primary" />
          <span className="hidden sm:inline">证据驱动的结构化阅读</span>
        </span>
      </div>
    </header>
  );
}
