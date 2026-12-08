"use client";

import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { Importance } from "@/components/importance";
import { ErrorState, LoadingGrid } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useApiQuery } from "@/hooks/use-api-query";
import type { BookDetail, ChapterDetail, EventDetail, EventListResponse } from "@/lib/types";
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
  const book = useApiQuery<BookDetail>(`/api/books/${bookId}`);
  const [selectedId, setSelectedId] = useState<number | null>(Number.isInteger(requestedEventId) && requestedEventId > 0 ? requestedEventId : null);
  const effectiveSelectedId = selectedId ?? (evidenceRange ? null : events.data?.items[0]?.id ?? null);
  const bookTitle = book.data && "title" in book.data ? book.data.title : null;

  if (chapter.loading || events.loading) return <main className="page-shell py-10"><LoadingGrid count={2} /></main>;
  const error = chapter.error || events.error;
  if (error) return <main className="page-shell py-10"><ErrorState error={error} /></main>;
  if (!chapter.data) return null;

  return (
    <main className="page-shell py-8 lg:py-12">
      <Button asChild variant="ghost" size="sm" className="-ml-3 mb-4">
        <Link href={`/books/${bookId}/chapters`}><ArrowLeft className="size-4" />返回章节地图</Link>
      </Button>
      <div className="running-head">
        {bookTitle ? <span>{bookTitle}</span> : null}
        {bookTitle ? <span aria-hidden="true">·</span> : null}
        <span>第 {chapter.data.chapter_number} 章 {chapter.data.title}</span>
      </div>

      <header className="mx-auto mt-8 max-w-[40rem] text-center">
        <p className="folio text-sm tracking-[0.28em] text-accent">第 {chapter.data.chapter_number} 章</p>
        <h2 className="mt-3 font-serif text-4xl font-semibold tracking-tight">{chapter.data.title}</h2>
        <div className="chapter-ornament mt-6" aria-hidden="true">❧</div>
      </header>

      <ChapterEpigraph chapter={chapter.data} />

      <ReadingSpread
        chapter={chapter.data}
        events={events.data?.items ?? []}
        selectedId={effectiveSelectedId}
        range={evidenceRange}
        onSelect={setSelectedId}
      />
    </main>
  );
}

function ChapterEpigraph({ chapter }: { chapter: ChapterDetail }) {
  if (!chapter.narrative_segments.length && !chapter.summary) return null;
  return (
    <div className="mx-auto mt-8 max-w-[38rem] text-center">
      <p className="text-[11px] tracking-[0.22em] text-muted">提要</p>
      {chapter.narrative_segments.length ? (
        <div className="mt-3 space-y-3">
          {chapter.narrative_segments.map((segment, index) => (
            <div key={`${segment.narrative_scope}-${segment.narrative_work ?? index}`}>
              <div className="mb-1 flex flex-wrap items-center justify-center gap-2">
                <Badge variant={segment.narrative_scope === "embedded" ? "accent" : "outline"}>
                  {segment.narrative_scope === "frame" ? "主线" : segment.narrative_scope === "paratext" ? "序言/评论" : "书中书"}
                </Badge>
                {segment.narrative_work ? <span className="font-serif text-xs">《{segment.narrative_work}》</span> : null}
              </div>
              <p className="font-serif text-sm leading-7 text-muted">{segment.summary}</p>
            </div>
          ))}
        </div>
      ) : <p className="mt-3 font-serif text-sm leading-7 text-muted">{chapter.summary}</p>}
    </div>
  );
}

function ReadingSpread({
  chapter,
  events,
  selectedId,
  range,
  onSelect,
}: {
  chapter: ChapterDetail;
  events: EventDetail[];
  selectedId: number | null;
  range: { start: number; end: number } | null;
  onSelect: (eventId: number) => void;
}) {
  const articleRef = useRef<HTMLElement>(null);
  const markRef = useRef<HTMLElement>(null);
  const noteRefs = useRef(new Map<number, HTMLButtonElement>());
  const [placements, setPlacements] = useState<Record<number, number>>({});
  const [marginHeight, setMarginHeight] = useState<number | null>(null);
  const pieces = useMemo(
    () => piecesFor(chapter.raw_text, events, selectedId, range),
    [chapter.raw_text, events, range, selectedId],
  );
  const notedEvents = useMemo(() => {
    const ids = pieces.flatMap((piece) => piece.type === "mark" && piece.eventId != null ? [piece.eventId] : []);
    return ids.map((id, index) => ({ event: events.find((item) => item.id === id)!, number: index + 1 })).filter((item) => item.event);
  }, [events, pieces]);

  useEffect(() => {
    markRef.current?.scrollIntoView({ block: "center", inline: "nearest" });
  }, [chapter.raw_text, range, selectedId]);

  useEffect(() => {
    const place = () => {
      const article = articleRef.current;
      const wide = typeof window.matchMedia === "function" && window.matchMedia("(min-width: 1024px)").matches;
      if (!article || !wide) {
        setMarginHeight(null);
        setPlacements((current) => Object.keys(current).length ? {} : current);
        return;
      }
      const marks = [...article.querySelectorAll<HTMLElement>("[data-note]")];
      let cursor = 0;
      const next: Record<number, number> = {};
      const ordered = marks
        .map((mark) => {
          const id = Number(mark.dataset.note);
          return { id, top: mark.offsetTop, height: noteRefs.current.get(id)?.offsetHeight ?? 72 };
        })
        .sort((left, right) => left.top - right.top);
      for (const item of ordered) {
        const top = Math.max(item.top - 4, cursor);
        next[item.id] = top;
        cursor = top + item.height + 16;
      }
      setMarginHeight(Math.max(article.offsetHeight, cursor));
      setPlacements((current) => {
        const keys = Object.keys(next);
        const same = keys.length === Object.keys(current).length && keys.every((key) => current[Number(key)] === next[Number(key)]);
        return same ? current : next;
      });
    };
    place();
    window.addEventListener("resize", place);
    return () => window.removeEventListener("resize", place);
  }, [pieces]);

  return (
    <div className="book-spread mx-auto mt-10 max-w-[62rem]">
      <article ref={articleRef} className="reading-copy">
        {pieces.map((piece, index) => {
          if (piece.type === "text") return <span key={index}>{piece.text}</span>;
          const number = piece.eventId == null ? null : notedEvents.find((item) => item.event.id === piece.eventId)?.number;
          const active = piece.active;
          return (
            <Fragment key={`${piece.eventId ?? "range"}-${index}`}>
              {number ? (
                <button type="button" className="evidence-cue" onClick={() => piece.eventId != null && onSelect(piece.eventId)} aria-label={`旁注 ${number}`}>
                  {number}
                </button>
              ) : null}
              <mark
                ref={active ? markRef : undefined}
                id={active ? "evidence-highlight" : undefined}
                data-note={piece.eventId ?? undefined}
                className={cn("evidence-mark", active && "is-active")}
                onClick={() => piece.eventId != null && onSelect(piece.eventId)}
              >
                {piece.text}
              </mark>
            </Fragment>
          );
        })}
      </article>
      <aside className={cn("marginalia", marginHeight != null && "is-placed")} style={marginHeight != null ? { height: marginHeight } : undefined} aria-label="旁注">
        {notedEvents.length ? notedEvents.map(({ event, number }) => (
          <button
            key={event.id}
            type="button"
            ref={(node) => {
              if (node) noteRefs.current.set(event.id, node);
              else noteRefs.current.delete(event.id);
            }}
            className={cn("marginalia-note", selectedId === event.id && "is-active")}
            style={marginHeight != null ? { top: placements[event.id] ?? 0 } : undefined}
            onClick={() => onSelect(event.id)}
          >
            <span className="folio text-sm text-accent">{number}</span>
            <span className="mt-1 flex items-center justify-between gap-2">
              <span className="font-serif text-sm text-foreground">{event.title}</span>
              <Importance value={event.importance} compact />
            </span>
            <span className="mt-1 block text-xs leading-5">{event.description}</span>
          </button>
        )) : <p className="font-serif text-sm text-muted">这一章没有旁注。原文仍可整段读完。</p>}
      </aside>
    </div>
  );
}

type Piece =
  | { type: "text"; text: string }
  | { type: "mark"; text: string; eventId: number | null; active: boolean };

function piecesFor(
  raw: string,
  events: EventDetail[],
  selectedId: number | null,
  range: { start: number; end: number } | null,
): Piece[] {
  const candidates: { start: number; end: number; eventId: number | null }[] = [];
  for (const event of events) {
    const span = eventSpan(raw, event);
    if (span) candidates.push({ ...span, eventId: event.id });
  }
  if (selectedId == null && range) {
    const span = rangeSpan(raw, range);
    if (span) candidates.push({ ...span, eventId: null });
  }
  candidates.sort((left, right) => left.start - right.start || left.end - right.end);
  const chosen: typeof candidates = [];
  let cursor = 0;
  for (const candidate of candidates) {
    if (candidate.start < cursor || candidate.end <= candidate.start) continue;
    chosen.push(candidate);
    cursor = candidate.end;
  }
  const selected = candidates.find((candidate) => candidate.eventId != null && candidate.eventId === selectedId);
  if (selected && !chosen.some((candidate) => candidate.eventId === selected.eventId && candidate.start === selected.start)) {
    const filtered = chosen.filter((candidate) => candidate.end <= selected.start || candidate.start >= selected.end);
    filtered.push(selected);
    filtered.sort((left, right) => left.start - right.start);
    chosen.splice(0, chosen.length, ...filtered);
  }

  const pieces: Piece[] = [];
  let at = 0;
  if (!chosen.length) return [{ type: "text", text: raw }];
  for (const span of chosen) {
    if (span.start > at) pieces.push({ type: "text", text: raw.slice(at, span.start) });
    pieces.push({
      type: "mark",
      text: raw.slice(span.start, span.end),
      eventId: span.eventId,
      active: span.eventId == null || span.eventId === selectedId,
    });
    at = span.end;
  }
  if (at < raw.length) pieces.push({ type: "text", text: raw.slice(at) });
  return pieces;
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
