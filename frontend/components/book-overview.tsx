"use client";

import Link from "next/link";
import { AlertTriangle, ArrowRight, BookMarked, CalendarRange, Layers3, Sparkles, UsersRound } from "lucide-react";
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
    <main className="page-shell py-9 lg:py-12">
      {loading ? <LoadingGrid count={3} /> : null}
      {error ? <ErrorState error={error} retry={() => { book.refetch(); characters.refetch(); events.refetch(); }} /> : null}
      {book.data && !error ? (
        <div className="space-y-10">
          {book.data.status === "failed" ? (
            <Card className="border-red-200 bg-red-50/70 p-6">
              <div className="flex items-start gap-3">
                <AlertTriangle className="mt-0.5 size-5 shrink-0 text-danger" />
                <div className="flex-1">
                  <h2 className="font-semibold">作品解析未完成</h2>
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
          <section className="grid gap-4 sm:grid-cols-3">
            <Metric icon={BookMarked} label="章节" value={book.data.total_chapters} />
            <Metric icon={UsersRound} label="人物" value={characters.data?.total ?? 0} />
            <Metric icon={CalendarRange} label="事件" value={events.data?.total ?? 0} />
            <Card className="p-5 sm:col-span-3">
              <p className="text-xs font-semibold text-muted">模型用量</p>
              <p className="mt-2 text-sm">{formatTokenUsage(book.data.llm_usage)}</p>
              <p className="mt-1 text-xs leading-5 text-muted">按已完成章节累计。中断后继续解析会接着记，已完成的章节不会再算一遍。</p>
            </Card>
          </section>

          <section className="grid gap-6 lg:grid-cols-[1.2fr_0.8fr]">
            <Card className="p-6 sm:p-8">
              <p className="eyebrow">About the work</p>
              <div className="flex items-center justify-between gap-3">
                <h2 className="mt-2 font-serif text-2xl font-semibold">作品综述</h2>
                {book.data.generated_summary ? <Badge variant="accent">AI 分层总结</Badge> : null}
              </div>
              <p className="mt-5 whitespace-pre-line text-sm leading-8 text-muted">
                {book.data.generated_summary || book.data.description || "当前作品尚未生成全书总结。你可以从章节摘要、人物档案和事件时间线开始探索。"}
              </p>
              {book.data.chapter_detection === "fallback" ? (
                <div className="mt-5 rounded-lg bg-amber-50 p-3 text-xs leading-6 text-amber-900">原文未识别出明确章节标题，当前内容采用长度切分。</div>
              ) : null}
            </Card>
            <Card className="bg-primary p-6 text-primary-foreground sm:p-8">
              <Sparkles className="size-5 text-[#d9b3a7]" />
              <h2 className="mt-5 font-serif text-2xl font-semibold">从哪里开始？</h2>
              <p className="mt-3 text-sm leading-7 text-white/75">先查看主要人物，再沿时间线观察他们跨章节的行动与关系变化。</p>
              <Button asChild className="mt-6 bg-white text-primary hover:bg-white/90">
                <Link href={`/books/${bookId}/characters`}>浏览人物 <ArrowRight className="size-4" /></Link>
              </Button>
            </Card>
          </section>

          {book.data.narrative_structure.frame_summary || book.data.narrative_structure.embedded_works?.length ? (
            <section>
              <div className="mb-5">
                <p className="eyebrow">Narrative architecture</p>
                <h2 className="mt-2 flex items-center gap-2 font-serif text-2xl font-semibold"><Layers3 className="size-5 text-primary" />叙事层结构</h2>
                {book.data.narrative_structure.structural_note ? <p className="mt-3 max-w-3xl text-sm leading-7 text-muted">{book.data.narrative_structure.structural_note}</p> : null}
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                {book.data.narrative_structure.frame_summary ? (
                  <Card className="border-primary/20 bg-primary/[0.035] p-6">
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
                    <p className="mt-4 border-t pt-3 text-xs leading-6 text-accent">{work.connection_to_frame}</p>
                  </Card>
                ))}
              </div>
            </section>
          ) : null}

          <section>
            <SectionHeading eyebrow="Character index" title="主要人物" href={`/books/${bookId}/characters`} />
            {majorCharacters.length ? (
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {majorCharacters.map((character) => (
                  <Link key={character.id} href={`/characters/${character.id}`} className="rounded-xl border bg-paper p-5 transition hover:-translate-y-0.5 hover:border-primary/35">
                    <div className="flex items-start justify-between gap-3">
                      <h3 className="font-serif text-lg font-semibold">{character.canonical_name}</h3>
                      <Badge variant="outline">{character.event_count} 事件</Badge>
                    </div>
                    <p className="mt-2 line-clamp-2 text-sm leading-6 text-muted">{character.description || "暂无人物描述"}</p>
                    {character.aliases.length ? <p className="mt-3 text-xs text-accent">又名：{character.aliases.join("、")}</p> : null}
                  </Link>
                ))}
              </div>
            ) : <EmptyState title="尚未提取人物" description="作品处理完成后，人物档案会出现在这里。" />}
          </section>

          <section>
            <SectionHeading eyebrow="High-importance events" title="关键事件" href={`/books/${bookId}/timeline`} />
            {importantEvents.length ? (
              <div className="grid gap-4 lg:grid-cols-2">{importantEvents.map((event) => <EventCard key={event.id} event={event} compact />)}</div>
            ) : <EmptyState title="尚未提取事件" description="章节中的关键行动与证据会在这里汇总。" />}
          </section>
        </div>
      ) : null}
    </main>
  );
}

function Metric({ icon: Icon, label, value }: { icon: typeof BookMarked; label: string; value: number }) {
  return (
    <Card className="flex items-center gap-4 p-5">
      <span className="grid size-10 place-items-center rounded-lg bg-primary/10 text-primary"><Icon className="size-5" /></span>
      <div><p className="font-serif text-2xl font-semibold">{value}</p><p className="text-xs font-semibold text-muted">{label}</p></div>
    </Card>
  );
}

function SectionHeading({ eyebrow, title, href }: { eyebrow: string; title: string; href: string }) {
  return (
    <div className="mb-5 flex items-end justify-between gap-4">
      <div><p className="eyebrow">{eyebrow}</p><h2 className="mt-2 font-serif text-2xl font-semibold">{title}</h2></div>
      <Link href={href} className="flex items-center gap-1 text-sm font-semibold text-primary">查看全部 <ArrowRight className="size-4" /></Link>
    </div>
  );
}
