"use client";

import Link from "next/link";
import { useState } from "react";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { deleteBook } from "@/lib/api";
import { formatDate, progressPercent } from "@/lib/format";
import type { BookSummary } from "@/lib/types";

export function BookCard({ book, onDeleted, index = 0 }: { book: BookSummary; onDeleted: () => void; index?: number }) {
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const href = book.status === "processing" ? `/books/${book.id}/processing` : `/books/${book.id}`;

  const remove = async () => {
    if (!window.confirm(`确定删除《${book.title}》及其结构化数据吗？`)) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      await deleteBook(book.id);
      onDeleted();
    } catch (error) {
      setDeleteError(error instanceof Error ? error.message : "删除失败，请重试");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <article
      className="catalog-row enter-item grid gap-3 border-b py-5 sm:grid-cols-[4.25rem_minmax(0,1fr)_auto] sm:items-baseline sm:gap-6"
      style={{ animationDelay: `${Math.min(index, 8) * 40}ms` }}
    >
      <p className="folio text-3xl text-accent">{String(book.total_chapters).padStart(2, "0")}</p>
      <div className="min-w-0">
        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <h3 className="font-serif text-2xl font-semibold tracking-tight">
            <Link href={href} className="hover:text-accent">{book.title}</Link>
          </h3>
          <span className="font-serif text-sm text-muted">{book.author || "作者未知"}</span>
        </div>
        <p className="mt-1 line-clamp-2 text-sm leading-6 text-muted">{book.description || "打开后可以查看章节、人物与关键事件。"}</p>
        <p className="mt-2 text-xs tracking-wide text-muted">{book.total_chapters} 章 · {formatDate(book.created_at)}</p>
        {book.status === "processing" ? (
          <div className="mt-3 h-px max-w-xs overflow-hidden bg-rule">
            <div className="h-full bg-accent" style={{ width: `${progressPercent(book.processed_chapters, book.total_chapters)}%` }} />
          </div>
        ) : null}
        {deleteError ? <p role="alert" className="mt-2 text-xs text-danger">{deleteError}</p> : null}
      </div>
      <div className="flex items-center gap-3 sm:flex-col sm:items-end">
        <StatusBadge status={book.status} />
        <Button asChild variant="ghost" size="sm"><Link href={href}>打开</Link></Button>
        {book.status !== "processing" ? (
          <Button variant="ghost" size="sm" aria-label={`删除 ${book.title}`} disabled={deleting} onClick={remove}>移出</Button>
        ) : null}
      </div>
    </article>
  );
}
