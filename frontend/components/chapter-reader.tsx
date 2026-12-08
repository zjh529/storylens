"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowLeft, BookOpenText } from "lucide-react";
import { Importance } from "@/components/importance";
import { EmptyState, ErrorState, LoadingGrid } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useApiQuery } from "@/hooks/use-api-query";
import type { ChapterDetail, EventDetail, EventListResponse } from "@/lib/types";
import { cn } from "@/lib/utils";

export function ChapterReader({ bookId, chapterId }: { bookId: number; chapterId: number }) {
  const searchParams = useSearchParams();
  const requestedEventId = Number(searchParams.get("event"));
  const startParam = Number(searchParams.get("start"));
  const endParam = Number(searchParams.get("end"));
  const evidenceRange =
    Number.isInteger(startParam) && Number.isInteger(endParam) && startParam >= 0 && endParam > startParam
      ? { start: startParam, end: endParam }
      : null;
  const chapter = useApiQuery<ChapterDetail>(`/api/chapters/${chapterId}`);
  const events = useApiQuery<EventListResponse>(`/api/books/${bookId}/events?chapter_id=${chapterId}`);
  const [selectedId, setSelectedId] = useState<number | null>(Number.isInteger(requestedEventId) && requestedEventId > 0 ? requestedEventId : null);
  const effectiveSelectedId = selectedId ?? (evidenceRange ? null : events.data?.items[0]?.id ?? null);
  const selectedEvent = events.data?.items.find((event) => event.id === effectiveSelectedId) ?? null;

  if (chapter.loading || events.loading) return <main className="page-shell py-10"><LoadingGrid count={2} /></main>;
  const error = chapter.error || events.error;
  if (error) return <main className="page-shell py-10"><ErrorState error={error} /></main>;
  if (!chapter.data) return null;

  return (
    <main className="page-shell py-10 lg:py-14">
      <Button asChild variant="ghost" size="sm" className="-ml-3 mb-5"><Link href={`/books/${bookId}/chapters`}><ArrowLeft className="size-4" />返回章节地图</Link></Button>
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-start">
        <article>
          <p className="eyebrow">第 {chapter.data.chapter_number} 章</p>
          <h2 className="mt-3 font-serif text-3xl font-semibold tracking-tight">{chapter.data.title}</h2>
          <div className="mt-6 border-y py-5">
            <p className="text-xs tracking-[0.18em] text-accent">本章摘要</p>
            {chapter.data.narrative_segments.length ? (
              <div className="mt-3 space-y-3">
                {chapter.data.narrative_segments.map((segment, index) => (
                  <div key={`${segment.narrative_scope}-${segment.narrative_work ?? index}`}>
                    <div className="mb-2 flex flex-wrap items-center gap-2">
                      <Badge variant={segment.narrative_scope === "embedded" ? "accent" : "outline"}>
                        {segment.narrative_scope === "frame" ? "主线" : segment.narrative_scope === "paratext" ? "序言/评论" : "书中书"}
                      </Badge>
                      {segment.narrative_work ? <span className="font-serif text-xs">《{segment.narrative_work}》</span> : null}
                    </div>
                    <p className="text-sm leading-7 text-muted">{segment.summary}</p>
                  </div>
                ))}
              </div>
            ) : <p className="mt-3 font-serif text-sm leading-7 text-muted">{chapter.data.summary || "暂无摘要"}</p>}
          </div>
          <Card className="mt-6 overflow-hidden bg-paper-strong">
            <div className="flex items-center justify-between border-b px-5 py-4">
              <span className="flex items-center gap-2 font-serif text-sm"><BookOpenText className="size-4 text-accent" strokeWidth={1.5} />原文</span>
              {selectedEvent || evidenceRange ? <Badge variant="accent">已定位证据</Badge> : null}
            </div>
            <div className="px-5 py-7 sm:px-8 sm:py-9"><EvidenceText chapter={chapter.data} event={selectedEvent} range={evidenceRange} /></div>
          </Card>
        </article>

        <aside className="lg:sticky lg:top-20">
          <div className="mb-4"><p className="eyebrow">证据</p><h2 className="mt-3 font-serif text-xl font-semibold">本章事件</h2></div>
          {events.data?.items.length ? (
            <div className="divide-y border-y">
              {events.data.items.map((event) => (
                <button
                  key={event.id}
                  type="button"
                  onClick={() => setSelectedId(event.id)}
                  className={cn(
                    "w-full border-l-2 border-transparent py-4 pl-3 text-left transition",
                    effectiveSelectedId === event.id ? "border-accent bg-accent-soft/40" : "hover:bg-paper/70",
                  )}
                >
                  <div className="flex items-center justify-between gap-2"><span className="font-serif font-semibold">{event.title}</span><Importance value={event.importance} compact /></div>
                  <p className="mt-2 line-clamp-2 text-xs leading-5 text-muted">{event.description}</p>
                  <p className="mt-3 line-clamp-3 border-l border-accent/40 pl-2 font-serif text-xs leading-5 text-foreground/75">{event.evidence}</p>
                </button>
              ))}
            </div>
          ) : <EmptyState title="没有结构化事件" description="本章仍可阅读完整原文。" />}
        </aside>
      </div>
    </main>
  );
}

function EvidenceText({
  chapter,
  event,
  range,
}: {
  chapter: ChapterDetail;
  event: EventDetail | null;
  range: { start: number; end: number } | null;
}) {
  const markRef = useRef<HTMLElement>(null);
  const parts = useMemo(() => {
    const span = event ? eventSpan(chapter.raw_text, event) : rangeSpan(chapter.raw_text, range);
    if (!span) return null;
    return [
      chapter.raw_text.slice(0, span.start),
      chapter.raw_text.slice(span.start, span.end),
      chapter.raw_text.slice(span.end),
    ] as const;
  }, [chapter.raw_text, event, range]);

  useEffect(() => {
    if (!parts) return;
    markRef.current?.scrollIntoView({ block: "center", inline: "nearest" });
  }, [parts]);

  if (!parts) return <div className="reading-copy">{chapter.raw_text}</div>;
  return (
    <div className="reading-copy">
      {parts[0]}
      <mark
        ref={markRef}
        id="evidence-highlight"
        className="evidence-mark"
      >
        {parts[1]}
      </mark>
      {parts[2]}
    </div>
  );
}

function eventSpan(rawText: string, event: EventDetail): { start: number; end: number } | null {
  let start = event.source_start ?? rawText.indexOf(event.evidence);
  let end = event.source_end ?? start + event.evidence.length;
  if (start < 0 || end < start || rawText.slice(start, end) !== event.evidence) {
    start = rawText.indexOf(event.evidence);
    end = start + event.evidence.length;
  }
  if (start < 0) return null;
  return { start, end };
}

function rangeSpan(
  rawText: string,
  range: { start: number; end: number } | null,
): { start: number; end: number } | null {
  if (!range || range.start < 0 || range.end > rawText.length || range.end <= range.start) return null;
  return range;
}
