"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { StatusBadge } from "@/components/status-badge";
import { useApiQuery } from "@/hooks/use-api-query";
import type { BookDetail } from "@/lib/types";
import { cn } from "@/lib/utils";

const navigation = [
  { suffix: "", label: "总览" },
  { suffix: "/chapters", label: "章节" },
  { suffix: "/characters", label: "人物" },
  { suffix: "/timeline", label: "事件" },
  { suffix: "/relationships", label: "关系" },
];

export function BookWorkspace({ bookId, children }: { bookId: number; children: ReactNode }) {
  const pathname = usePathname();
  const book = useApiQuery<BookDetail>(Number.isFinite(bookId) ? `/api/books/${bookId}` : null);
  const isProcessing = pathname.endsWith("/processing");

  return (
    <>
      <section className="border-b bg-paper/45">
        <div className="page-shell pt-8">
          <Link href="/" className="font-serif text-sm text-muted hover:text-accent">返回书架</Link>
          <div className="mt-4 flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
                {book.data?.title ?? (book.loading ? "正在读取作品…" : "作品")}
              </h1>
              <p className="mt-2 font-serif text-sm text-muted">{book.data?.author || "作者未知"}</p>
            </div>
            {book.data ? <StatusBadge status={book.data.status} /> : null}
          </div>

          {!isProcessing ? (
            <nav className="-mb-px mt-8 flex gap-6 overflow-x-auto" aria-label="作品导航">
              {navigation.map(({ suffix, label }) => {
                const href = `/books/${bookId}${suffix}`;
                const active = suffix === "" ? pathname === href : pathname.startsWith(href);
                return (
                  <Link
                    key={suffix}
                    href={href}
                    className={cn(
                      "shrink-0 border-b-2 pb-3 font-serif text-base tracking-wide transition-colors",
                      active ? "border-accent text-foreground" : "border-transparent text-muted hover:text-foreground",
                    )}
                  >
                    {label}
                  </Link>
                );
              })}
            </nav>
          ) : <div className="h-8" />}
        </div>
      </section>
      {children}
    </>
  );
}
