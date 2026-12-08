"use client";

import Link from "next/link";
import { BookCard } from "@/components/book-card";
import { EmptyState, ErrorState, LoadingGrid } from "@/components/query-state";
import { UploadBook } from "@/components/upload-book";
import { useApiQuery } from "@/hooks/use-api-query";
import type { BookListResponse } from "@/lib/types";

const contents = [
  ["一", "章节", "按原作顺序读摘要，并翻回原文"],
  ["二", "人物", "顺着一个人，看他在各章做了什么"],
  ["三", "关系", "只记文中写明的人际"],
];

export function HomeScreen() {
  const books = useApiQuery<BookListResponse>("/api/books");

  return (
    <main>
      <section className="page-shell py-16 text-center sm:py-24">
        <p className="font-display text-sm tracking-[0.42em] text-accent">STORYLENS</p>
        <h1 className="text-balance mx-auto mt-6 max-w-3xl font-serif text-4xl font-semibold leading-[1.25] tracking-tight sm:text-5xl lg:text-6xl">
          一部长篇的人物、事件与关系，<span className="text-accent">都能回到原文。</span>
        </h1>
        <p className="mx-auto mt-6 max-w-xl font-serif text-lg leading-9 text-muted">
          把 TXT 与 EPUB 收进这间阅读室。整理出来的每一条，都留着可以翻回去的原文。
        </p>
        <div className="chapter-ornament mx-auto mt-10" aria-hidden="true">❧</div>
        <ol className="mx-auto mt-10 max-w-md text-left">
          {contents.map(([number, title, detail]) => (
            <li key={number} className="grid grid-cols-[2.5rem_4.5rem_1fr] items-baseline gap-2 border-b border-rule/80 py-3.5">
              <span className="font-serif text-lg text-accent">{number}</span>
              <span className="font-serif text-lg">{title}</span>
              <span className="text-sm text-muted">{detail}</span>
            </li>
          ))}
        </ol>
      </section>

      <UploadBook />

      <section className="page-shell py-14 lg:py-16">
        <div className="mb-2 flex items-end justify-between gap-4">
          <div>
            <p className="eyebrow">藏书</p>
            <h2 className="mt-3 font-serif text-3xl font-semibold tracking-tight">目录</h2>
          </div>
          {books.data?.total ? (
            <Link href="#upload" className="font-serif text-sm text-accent">再放一本</Link>
          ) : null}
        </div>
        <p className="mb-6 max-w-xl text-sm leading-7 text-muted">架上的书按收入的次序排着。打开一本，就能从总览翻到章节。</p>

        {books.loading ? <LoadingGrid /> : null}
        {books.error ? <ErrorState error={books.error} retry={books.refetch} /> : null}
        {books.data?.total === 0 ? (
          <EmptyState title="书架还是空的" description="先把一本 TXT 或 EPUB 放上来，第一份阅读档案会出现在这张目录里。" />
        ) : null}
        {books.data?.items.length ? (
          <div className="border-t">
            {books.data.items.map((book, index) => (
              <BookCard key={book.id} book={book} index={index} onDeleted={books.refetch} />
            ))}
          </div>
        ) : null}
      </section>

      <footer className="border-t">
        <div className="page-shell grid gap-6 py-12 text-center sm:py-14">
          <p className="font-display text-sm tracking-[0.35em] text-accent">COLOPHON</p>
          <p className="mx-auto max-w-lg font-serif text-lg leading-9">
            此版只著录谁出现、做了什么、彼此有何明确关系。不写象征，也不下判断。
          </p>
          <p className="font-serif text-sm tracking-[0.18em] text-muted">StoryLens 阅读室 · 证据留在原文里</p>
        </div>
      </footer>
    </main>
  );
}
