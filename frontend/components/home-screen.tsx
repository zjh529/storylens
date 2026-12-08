"use client";

import { ArrowRight, BookOpen, Network, Quote, Sparkles } from "lucide-react";
import Link from "next/link";
import { BookCard } from "@/components/book-card";
import { EmptyState, ErrorState, LoadingGrid } from "@/components/query-state";
import { UploadBook } from "@/components/upload-book";
import { useApiQuery } from "@/hooks/use-api-query";
import type { BookListResponse } from "@/lib/types";

export function HomeScreen() {
  const books = useApiQuery<BookListResponse>("/api/books");

  return (
    <main>
      <section className="page-shell grid gap-10 py-14 lg:grid-cols-[1.05fr_0.95fr] lg:items-center lg:py-20">
        <div>
          <p className="eyebrow">Explore the novel</p>
          <h1 className="text-balance mt-5 max-w-3xl font-serif text-4xl font-semibold leading-[1.12] tracking-[-0.025em] sm:text-5xl lg:text-6xl">
            让长篇故事的脉络，<span className="text-primary">清晰可见。</span>
          </h1>
          <p className="mt-6 max-w-2xl text-base leading-8 text-muted sm:text-lg">
            StoryLens 将 TXT 与 EPUB 小说拆解为章节、人物、事件和关系网络。每一条 AI
            结构化结果都保留原文证据，让你快速回到故事发生的地方。
          </p>
          <div className="mt-8 grid max-w-xl grid-cols-3 gap-3">
            {[
              [BookOpen, "章节地图"],
              [Sparkles, "人物轨迹"],
              [Network, "关系网络"],
            ].map(([Icon, label]) => (
              <div key={String(label)} className="rounded-lg border bg-white/45 p-3 text-sm font-semibold">
                <Icon className="mb-2 size-4 text-accent" />
                {String(label)}
              </div>
            ))}
          </div>
        </div>
        <UploadBook />
      </section>

      <section className="border-y bg-primary/[0.045]">
        <div className="page-shell flex items-start gap-4 py-6 text-sm leading-7 text-muted">
          <Quote className="mt-1 size-5 shrink-0 text-accent" />
          <p>V1 专注于“谁出现了、做了什么、彼此有何明确关系”，不生成象征分析或文学价值判断。</p>
        </div>
      </section>

      <section className="page-shell py-12 lg:py-16">
        <div className="mb-7 flex items-end justify-between gap-4">
          <div>
            <p className="eyebrow">Your library</p>
            <h2 className="mt-2 font-serif text-3xl font-semibold">作品书架</h2>
          </div>
          {books.data?.total ? (
            <Link href="#upload" className="hidden items-center gap-2 text-sm font-semibold text-primary sm:flex">
              添加作品 <ArrowRight className="size-4" />
            </Link>
          ) : null}
        </div>

        {books.loading ? <LoadingGrid /> : null}
        {books.error ? <ErrorState error={books.error} retry={books.refetch} /> : null}
        {books.data?.total === 0 ? (
          <EmptyState title="书架还是空的" description="上传一本 TXT 或 EPUB，第一份结构化阅读档案会出现在这里。" />
        ) : null}
        {books.data?.items.length ? (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {books.data.items.map((book) => (
              <BookCard key={book.id} book={book} onDeleted={books.refetch} />
            ))}
          </div>
        ) : null}
      </section>
    </main>
  );
}
