"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { EmptyState, ErrorState, LoadingGrid } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { useApiQuery } from "@/hooks/use-api-query";
import type { ChapterListResponse, EventDetail, EventListResponse, NarrativeSegment } from "@/lib/types";

export function ChaptersScreen({ bookId }: { bookId: number }) {
  const chapters = useApiQuery<ChapterListResponse>(`/api/books/${bookId}/chapters`);
  const events = useApiQuery<EventListResponse>(`/api/books/${bookId}/events`);
  const error = chapters.error || events.error;

  return (
    <main className="page-shell py-10 lg:py-14">
      <div className="mb-8 border-b pb-5">
        <p className="eyebrow">目录</p>
        <h2 className="mt-3 font-serif text-3xl font-semibold tracking-tight">章节地图</h2>
        <p className="mt-3 max-w-2xl text-sm leading-7 text-muted">按原作顺序浏览章节摘要、出场人物和关键事件，并随时回到完整原文。</p>
      </div>

      {chapters.loading || events.loading ? <LoadingGrid count={4} /> : null}
      {error ? <ErrorState error={error} retry={() => { chapters.refetch(); events.refetch(); }} /> : null}
      {chapters.data?.total === 0 ? <EmptyState title="没有章节" description="作品尚未完成章节解析。" /> : null}
      {chapters.data?.items.length ? (
        <div className="divide-y border-y">
          {chapters.data.items.map((chapter) => {
            const chapterEvents = events.data?.items.filter((event) => event.chapter.id === chapter.id) ?? [];
            const characters = uniqueCharacters(chapterEvents);
            return (
              <article
                key={chapter.id}
                className="catalog-row enter-item grid gap-4 py-7 lg:grid-cols-[5.5rem_minmax(0,1fr)_auto] lg:gap-8"
                style={{ animationDelay: `${Math.min(chapter.chapter_number, 8) * 40}ms` }}
              >
                <p className="folio text-4xl text-accent">{String(chapter.chapter_number).padStart(2, "0")}</p>
                <div>
                  <h3 className="font-serif text-xl font-semibold tracking-tight">{chapter.title}</h3>
                  <p className="mt-1 text-xs tracking-wide text-muted">{chapter.event_count} 个事件</p>
                  <NarrativeSummary segments={chapter.narrative_segments} fallback={chapter.summary} />
                  <div className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1">
                    {characters.length ? characters.slice(0, 7).map((character) => (
                      <Badge key={character.id} variant="outline">{character.canonical_name}</Badge>
                    )) : <span className="text-xs text-muted">未标记人物</span>}
                  </div>
                  {chapterEvents.length ? (
                    <p className="mt-4 border-l border-accent/40 pl-3 text-sm text-muted">
                      <span className="mr-2 font-serif text-accent">要事</span>
                      {chapterEvents.slice(0, 3).map((event) => event.title).join(" · ")}
                    </p>
                  ) : null}
                </div>
                <Link href={`/books/${bookId}/chapters/${chapter.id}`} className="inline-flex items-center gap-2 self-start font-serif text-sm text-accent hover:underline">
                  阅读本章 <ArrowRight className="size-4" />
                </Link>
              </article>
            );
          })}
        </div>
      ) : null}
    </main>
  );
}

function NarrativeSummary({ segments, fallback }: { segments: NarrativeSegment[]; fallback: string | null }) {
  if (!segments.length) return <p className="mt-3 text-sm leading-7 text-muted">{fallback || "本章暂无结构化摘要。"}</p>;
  return (
    <div className="mt-4 space-y-3">
      {segments.map((segment, index) => (
        <div key={`${segment.narrative_scope}-${segment.narrative_work ?? index}`}>
          <div className="mb-1.5 flex items-center gap-2">
            <Badge variant={segment.narrative_scope === "embedded" ? "accent" : "outline"}>
              {segment.narrative_scope === "frame" ? "主线" : segment.narrative_scope === "paratext" ? "序言/评论" : "书中书"}
            </Badge>
            {segment.narrative_work ? <span className="font-serif text-xs">《{segment.narrative_work}》</span> : null}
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
