"use client";

import Link from "next/link";
import { ArrowRight, BookText, Sparkles, UsersRound } from "lucide-react";
import { EmptyState, ErrorState, LoadingGrid } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { useApiQuery } from "@/hooks/use-api-query";
import type { ChapterListResponse, EventDetail, EventListResponse, NarrativeSegment } from "@/lib/types";

export function ChaptersScreen({ bookId }: { bookId: number }) {
  const chapters = useApiQuery<ChapterListResponse>(`/api/books/${bookId}/chapters`);
  const events = useApiQuery<EventListResponse>(`/api/books/${bookId}/events`);
  const error = chapters.error || events.error;

  return (
    <main className="page-shell py-9 lg:py-12">
      <div className="mb-8">
        <p className="eyebrow">Chapter map</p>
        <h2 className="mt-2 font-serif text-3xl font-semibold">章节地图</h2>
        <p className="mt-3 max-w-2xl text-sm leading-7 text-muted">按原作顺序浏览章节摘要、出场人物和关键事件，并随时回到完整原文。</p>
      </div>

      {chapters.loading || events.loading ? <LoadingGrid count={4} /> : null}
      {error ? <ErrorState error={error} retry={() => { chapters.refetch(); events.refetch(); }} /> : null}
      {chapters.data?.total === 0 ? <EmptyState title="没有章节" description="作品尚未完成章节解析。" /> : null}
      {chapters.data?.items.length ? (
        <div className="space-y-4">
          {chapters.data.items.map((chapter) => {
            const chapterEvents = events.data?.items.filter((event) => event.chapter.id === chapter.id) ?? [];
            const characters = uniqueCharacters(chapterEvents);
            return (
              <Card key={chapter.id} className="grid gap-5 p-5 sm:p-6 lg:grid-cols-[9rem_1fr_auto] lg:items-start">
                <div>
                  <p className="eyebrow">Chapter {chapter.chapter_number}</p>
                  <p className="mt-2 text-xs text-muted">{chapter.event_count} 个事件</p>
                </div>
                <div>
                  <h3 className="font-serif text-xl font-semibold">{chapter.title}</h3>
                  <NarrativeSummary segments={chapter.narrative_segments} fallback={chapter.summary} />
                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    <UsersRound className="size-3.5 text-muted" />
                    {characters.length ? characters.slice(0, 7).map((character) => (
                      <Badge key={character.id} variant="outline">{character.canonical_name}</Badge>
                    )) : <span className="text-xs text-muted">未标记人物</span>}
                  </div>
                  {chapterEvents.length ? (
                    <div className="mt-4 border-l-2 border-accent/35 pl-3">
                      <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-accent"><Sparkles className="size-3.5" />关键事件</p>
                      <p className="text-sm text-muted">{chapterEvents.slice(0, 3).map((event) => event.title).join(" · ")}</p>
                    </div>
                  ) : null}
                </div>
                <Link href={`/books/${bookId}/chapters/${chapter.id}`} className="inline-flex items-center gap-2 text-sm font-semibold text-primary hover:underline">
                  <BookText className="size-4" /> 阅读本章 <ArrowRight className="size-4" />
                </Link>
              </Card>
            );
          })}
        </div>
      ) : null}
    </main>
  );
}

function NarrativeSummary({ segments, fallback }: { segments: NarrativeSegment[]; fallback: string | null }) {
  if (!segments.length) return <p className="mt-2 text-sm leading-7 text-muted">{fallback || "本章暂无结构化摘要。"}</p>;
  return (
    <div className="mt-3 space-y-2">
      {segments.map((segment, index) => (
        <div key={`${segment.narrative_scope}-${segment.narrative_work ?? index}`} className="rounded-lg bg-muted-soft/55 px-3 py-2.5">
          <div className="mb-1.5 flex items-center gap-2">
            <Badge variant={segment.narrative_scope === "embedded" ? "accent" : "outline"}>
              {segment.narrative_scope === "frame" ? "主线" : segment.narrative_scope === "paratext" ? "序言/评论" : "书中书"}
            </Badge>
            {segment.narrative_work ? <span className="text-xs font-semibold">《{segment.narrative_work}》</span> : null}
          </div>
          <p className="text-sm leading-7 text-muted">{segment.summary}</p>
        </div>
      ))}
    </div>
  );
}

function uniqueCharacters(events: EventDetail[]) {
  const characters = new Map<number, EventDetail["characters"][number]>();
  for (const event of events) {
    for (const character of event.characters) characters.set(character.id, character);
  }
  return [...characters.values()];
}
