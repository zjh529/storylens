"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { BookCard } from "@/components/book-card";
import { EmptyState, ErrorState, LoadingGrid } from "@/components/query-state";
import { UploadBook } from "@/components/upload-book";
import { useApiQuery } from "@/hooks/use-api-query";
import type { BookListResponse } from "@/lib/types";

const index = [
  ["01", "章节地图", "按原作顺序看摘要，并打开原文"],
  ["02", "人物轨迹", "某人在各章做了什么"],
  ["03", "关系网络", "文中写明的人际"],
];

export function HomeScreen() {
  const books = useApiQuery<BookListResponse>("/api/books");

  return (
    <main>
      <section className="page-shell grid gap-14 py-14 lg:grid-cols-[minmax(0,1.12fr)_minmax(20rem,0.88fr)] lg:items-start lg:gap-16 lg:py-20">
        <div>
          <p className="eyebrow">开卷</p>
          <h1 className="text-balance mt-5 max-w-3xl font-serif text-4xl font-semibold leading-[1.18] tracking-tight sm:text-5xl lg:text-[3.4rem]">
            一部长篇的人物、事件与关系，<span className="text-accent">都能回到原文。</span>
          </h1>
          <p className="mt-6 max-w-xl font-serif text-lg font-normal leading-9 text-muted">
            把 TXT 或 EPUB 整理成章节、人物、事件和关系。每条结果都留着原文证据，方便回到故事发生的地方。
          </p>
          <ol className="mt-10 max-w-md border-y">
            {index.map(([number, title, detail]) => (
              <li key={number} className="grid grid-cols-[3.2rem_1fr] items-baseline gap-3 border-b py-3.5 last:border-b-0">
                <span className="folio text-2xl text-accent">{number}</span>
                <span>
                  <span className="font-serif text-lg">{title}</span>
                  <span className="mt-0.5 block text-sm text-muted">{detail}</span>
                </span>
              </li>
            ))}
          </ol>
        </div>
        <UploadBook />
      </section>

      <section className="border-y bg-paper/55">
        <blockquote className="page-shell py-8 text-center font-serif text-lg leading-9 text-foreground/85 sm:text-xl">
          <span className="text-accent">“</span>
          这里只整理谁出现、做了什么、彼此有何明确关系，不写象征分析，也不下文学判断。
          <span className="text-accent">”</span>
        </blockquote>
      </section>

      <section className="page-shell py-14 lg:py-16">
        <div className="mb-8 flex items-end justify-between gap-4 border-b pb-4">
          <div>
            <p className="eyebrow">藏书</p>
            <h2 className="mt-3 font-serif text-3xl font-semibold tracking-tight">作品书架</h2>
          </div>
          {books.data?.total ? (
            <Link href="#upload" className="hidden items-center gap-2 font-serif text-sm text-accent sm:flex">
              添加作品 <ArrowRight className="size-4" />
            </Link>
          ) : null}
        </div>

        {books.loading ? <LoadingGrid /> : null}
        {books.error ? <ErrorState error={books.error} retry={books.refetch} /> : null}
        {books.data?.total === 0 ? (
          <EmptyState title="书架还是空的" description="上传一本 TXT 或 EPUB，第一份阅读档案会出现在这里。" />
        ) : null}
        {books.data?.items.length ? (
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {books.data.items.map((book) => (
              <BookCard key={book.id} book={book} onDeleted={books.refetch} />
            ))}
          </div>
        ) : null}
      </section>

      <footer className="page-shell border-t py-8 text-center font-serif text-sm tracking-[0.18em] text-muted">
        StoryLens · 证据留在原文里
      </footer>
    </main>
  );
}
