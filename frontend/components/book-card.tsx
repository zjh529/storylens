"use client";

import Link from "next/link";
import { ArrowUpRight, BookOpen, Clock3, Trash2 } from "lucide-react";
import { useState } from "react";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { deleteBook } from "@/lib/api";
import { formatDate, progressPercent } from "@/lib/format";
import type { BookSummary } from "@/lib/types";

export function BookCard({ book, onDeleted }: { book: BookSummary; onDeleted: () => void }) {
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
    <Card className="group flex min-h-64 flex-col transition hover:-translate-y-0.5 hover:border-primary/35 hover:shadow-md">
      <CardHeader>
        <div className="mb-3 flex items-center justify-between">
          <span className="grid size-9 place-items-center rounded-lg bg-muted-soft text-primary"><BookOpen className="size-4" /></span>
          <StatusBadge status={book.status} />
        </div>
        <CardTitle className="line-clamp-2">{book.title}</CardTitle>
        <p className="text-sm text-muted">{book.author || "作者未知"}</p>
      </CardHeader>
      <CardContent className="flex-1">
        <p className="line-clamp-2 text-sm leading-6 text-muted">{book.description || "等待你进入作品，查看章节、人物与关键事件。"}</p>
        <div className="mt-4 flex items-center gap-4 text-xs text-muted">
          <span>{book.total_chapters} 章</span>
          <span className="flex items-center gap-1"><Clock3 className="size-3.5" />{formatDate(book.created_at)}</span>
        </div>
        {book.status === "processing" ? (
          <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-muted-soft">
            <div className="h-full bg-accent" style={{ width: `${progressPercent(book.processed_chapters, book.total_chapters)}%` }} />
          </div>
        ) : null}
      </CardContent>
      <CardFooter className="justify-between gap-2">
        <Button asChild variant="outline" size="sm"><Link href={href}>打开作品 <ArrowUpRight className="size-3.5" /></Link></Button>
        {book.status !== "processing" ? (
          <Button variant="ghost" size="icon" aria-label={`删除 ${book.title}`} disabled={deleting} onClick={remove}><Trash2 className="size-4 text-muted" /></Button>
        ) : null}
      </CardFooter>
      {deleteError ? <p role="alert" className="px-5 pb-4 text-xs text-danger">{deleteError}</p> : null}
    </Card>
  );
}
