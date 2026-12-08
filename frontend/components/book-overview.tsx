"use client";

import Link from "next/link";
import { AlertTriangle, ArrowRight } from "lucide-react";
import { EventCard } from "@/components/event-card";
import { FailedBookActions } from "@/components/failed-book-actions";
import { EmptyState, ErrorState, LoadingGrid } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useApiQuery } from "@/hooks/use-api-query";
import { formatTokenUsage } from "@/lib/format";
import type { BookDetail, CharacterListResponse, EventListResponse } from "@/lib/types";

export function BookOverview({ bookId }: { bookId: number }) {
  const book = useApiQuery<BookDetail>(`/api/books/${bookId}`);
  const characters = useApiQuery<CharacterListResponse>(`/api/books/${bookId}/characters`);
  const events = useApiQuery<EventListResponse>(`/api/books/${bookId}/events`);
  const error = book.error || characters.error || events.error;
  const loading = book.loading || characters.loading || events.loading;
  const majorCharacters = [...(characters.data?.items ?? [])].sort((a, b) => b.event_count - a.event_count).slice(0, 6);
  const importantEvents = [...(events.data?.items ?? [])].sort((a, b) => b.importance - a.importance || a.chapter.chapter_number - b.chapter.chapter_number).slice(0, 4);

  return (
    <main className="page-shell py-10 lg:py-14">
      {loading ? <LoadingGrid count={3} /> : null}
      {error ? <ErrorState error={error} retry={() => { book.refetch(); characters.refetch(); events.refetch(); }} /> : null}
      {book.data && !error ? (
        <div className="space-y-14">
          {book.data.status === "failed" ? (
            <Card className="border-danger/25 bg-danger-soft p-6">
              <div className="flex items-start gap-3">
                <AlertTriangle className="mt-1 size-5 shrink-0 text-danger" strokeWidth={1.5} />
                <div className="flex-1">
                  <h2 className="font-serif text-xl font-semibold">作品解析未完成</h2>
                  <p className="mt-2 text-sm leading-6 text-muted">{book.data.error_message || "后台处理发生未知错误。"}</p>
                  {book.data.total_chapters > 0 ? (
                    <p className="mt-1 text-xs text-muted">
                      已完成 {book.data.processed_chapters} / {book.data.total_chapters} 章
                    </p>
                  ) : null}
                  <div className="mt-4">
                    <FailedBookActions
                      bookId={bookId}
                      processedChapters={book.data.processed_chapters}
                      totalChapters={book.data.total_chapters}
                      align="start"
                    />
                  </div>
                </div>
              </div>
            </Card>
          ) : null}

          <section className="border-y">
            <div className="grid divide-y sm:grid-cols-3 sm:divide-x sm:divide-y-0">
              <Metric label="章节" value={book.data.total_chapters} />
              <Metric label="人物" value={characters.data?.total ?? 0} />
              <Metric label="事件" value={events.data?.total ?? 0} />
            </div>
            <div className="border-t px-1 py-4">
              <p className="text-sm">{formatTokenUsage(book.data.llm_usage)}</p>
              <p className="mt-1 text-xs leading-5 text-muted">按已完成章节累计。中断后继续解析会接着记，已完成的章节不会再算一遍。</p>
            </div>
          </section>

          <section className="grid gap-8 lg:grid-cols-[1.25fr_0.75fr]">
            <div>
              <div className="flex items-center justify-between gap-3">
                <div>
                  <p className="eyebrow">综述</p>
                  <h2 className="mt-3 font-serif text-2xl font-semibold tracking-tight">作品综述</h2>
                </div>
                {book.data.generated_summary ? <Badge variant="accent">AI 分层总结</Badge> : null}
              </div>
              <p className="mt-5 whitespace-pre-line font-serif text-base leading-8 text-foreground/85">
                {book.data.generated_summary || book.data.description || "当前作品尚未生成全书总结。你可以从章节摘要、人物档案和事件时间线开始探索。"}
              </p>
              {book.data.chapter_detection === "fallback" ? (
                <div className="note mt-5 px-4 py-3 text-xs leading-6">原文未识别出明确章节标题，当前内容采用长度切分。</div>
              ) : null}
            </div>
            <aside className="border-l border-accent/40 pl-6 lg:pl-8">
              <p className="eyebrow">入口</p>
              <h2 className="mt-3 font-serif text-2xl font-semibold tracking-tight">先从人物读起</h2>
              <p className="mt-3 text-sm leading-7 text-muted">看主要人物如何出场，再沿时间线核对他们的行动与关系。</p>
              <Button asChild variant="outline" className="mt-6">
                <Link href={`/books/${bookId}/characters`}>浏览人物 <ArrowRight className="size-4" /></Link>
              </Button>
            </aside>
          </section>

          {book.data.narrative_structure.frame_summary || book.data.narrative_structure.embedded_works?.length ? (
            <section>
              <div className="mb-6">
                <p className="eyebrow">结构</p>
                <h2 className="mt-3 font-serif text-2xl font-semibold tracking-tight">叙事层结构</h2>
                {book.data.narrative_structure.structural_note ? <p className="mt-3 max-w-3xl text-sm leading-7 text-muted">{book.data.narrative_structure.structural_note}</p> : null}
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                {book.data.narrative_structure.frame_summary ? (
                  <Card className="border-accent/25 p-6">
                    <Badge variant="outline">主线</Badge>
                    <h3 className="mt-3 font-serif text-xl font-semibold">主线叙事</h3>
                    <p className="mt-3 text-sm leading-7 text-muted">{book.data.narrative_structure.frame_summary}</p>
                  </Card>
                ) : null}
                {(book.data.narrative_structure.embedded_works ?? []).map((work) => (
                  <Card key={work.title} className="p-6">
                    <Badge variant="accent">书中书</Badge>
                    <h3 className="mt-3 font-serif text-xl font-semibold">《{work.title}》</h3>
                    <p className="mt-3 text-sm leading-7 text-muted">{work.summary}</p>
                    <p className="mt-4 border-t pt-3 font-serif text-sm leading-6 text-accent">{work.connection_to_frame}</p>
                  </Card>
                ))}
              </div>
            </section>
          ) : null}

          <section>
            <SectionHeading eyebrow="人名" title="主要人物" href={`/books/${bookId}/characters`} />
            {majorCharacters.length ? (
              <div className="grid gap-px border bg-border sm:grid-cols-2 lg:grid-cols-3">
                {majorCharacters.map((character) => (
                  <Link key={character.id} href={`/characters/${character.id}`} className="bg-paper p-5 transition hover:bg-paper-strong">
                    <div className="flex items-start justify-between gap-3">
                      <h3 className="font-serif text-lg font-semibold">{character.canonical_name}</h3>
                      <Badge variant="outline">{character.event_count} 事件</Badge>
                    </div>
                    <p className="mt-2 line-clamp-2 text-sm leading-6 text-muted">{character.description || "暂无人物描述"}</p>
                    {character.aliases.length ? <p className="mt-3 font-serif text-xs text-accent">又名 {character.aliases.join("、")}</p> : null}
                  </Link>
                ))}
              </div>
            ) : <EmptyState title="尚未提取人物" description="作品处理完成后，人物档案会出现在这里。" />}
          </section>

          <section>
            <SectionHeading eyebrow="要事" title="关键事件" href={`/books/${bookId}/timeline`} />
            {importantEvents.length ? (
              <div className="grid gap-4 lg:grid-cols-2">{importantEvents.map((event) => <EventCard key={event.id} event={event} compact />)}</div>
            ) : <EmptyState title="尚未提取事件" description="章节中的关键行动与证据会在这里汇总。" />}
          </section>
        </div>
      ) : null}
    </main>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return (
    <div className="px-1 py-5 sm:px-6 sm:first:pl-1">
      <p className="folio text-4xl">{value}</p>
      <p className="mt-2 text-xs tracking-[0.18em] text-muted">{label}</p>
    </div>
  );
}

function SectionHeading({ eyebrow, title, href }: { eyebrow: string; title: string; href: string }) {
  return (
    <div className="mb-5 flex items-end justify-between gap-4 border-b pb-3">
      <div>
        <p className="eyebrow">{eyebrow}</p>
        <h2 className="mt-3 font-serif text-2xl font-semibold tracking-tight">{title}</h2>
      </div>
      <Link href={href} className="flex items-center gap-1 font-serif text-sm text-accent">查看全部 <ArrowRight className="size-4" /></Link>
    </div>
  );
}
