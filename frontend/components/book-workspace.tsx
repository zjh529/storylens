"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { BookMarked, LayoutDashboard, ListTree, Network, UsersRound } from "lucide-react";
import { StatusBadge } from "@/components/status-badge";
import { useApiQuery } from "@/hooks/use-api-query";
import type { BookDetail } from "@/lib/types";
import { cn } from "@/lib/utils";

const navigation = [
  { suffix: "", label: "总览", icon: LayoutDashboard },
  { suffix: "/chapters", label: "章节", icon: BookMarked },
  { suffix: "/characters", label: "人物", icon: UsersRound },
  { suffix: "/timeline", label: "事件", icon: ListTree },
  { suffix: "/relationships", label: "关系", icon: Network },
];

export function BookWorkspace({ bookId, children }: { bookId: number; children: ReactNode }) {
  const pathname = usePathname();
  const book = useApiQuery<BookDetail>(Number.isFinite(bookId) ? `/api/books/${bookId}` : null);
  const isProcessing = pathname.endsWith("/processing");

  return (
    <>
      <section className="border-b bg-paper/70">
        <div className="page-shell py-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <Link href="/" className="text-xs font-semibold text-muted hover:text-primary">← 返回书架</Link>
              <h1 className="mt-2 font-serif text-2xl font-semibold sm:text-3xl">
                {book.data?.title ?? (book.loading ? "正在读取作品…" : "作品")}
              </h1>
              <p className="mt-1 text-sm text-muted">{book.data?.author || "作者未知"}</p>
            </div>
            {book.data ? <StatusBadge status={book.data.status} /> : null}
          </div>

          {!isProcessing ? (
            <nav className="mt-6 flex gap-1 overflow-x-auto pb-1" aria-label="作品导航">
              {navigation.map(({ suffix, label, icon: Icon }) => {
                const href = `/books/${bookId}${suffix}`;
                const active = suffix === "" ? pathname === href : pathname.startsWith(href);
                return (
                  <Link
                    key={suffix}
                    href={href}
                    className={cn(
                      "flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold transition",
                      active ? "bg-primary text-primary-foreground" : "text-muted hover:bg-muted-soft hover:text-foreground",
                    )}
                  >
                    <Icon className="size-4" /> {label}
                  </Link>
                );
              })}
            </nav>
          ) : null}
        </div>
      </section>
      {children}
    </>
  );
}
