"use client";

import { useMemo, useState } from "react";
import { Filter, ListFilter } from "lucide-react";
import { EventCard } from "@/components/event-card";
import { EmptyState, ErrorState, LoadingGrid } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useApiQuery } from "@/hooks/use-api-query";
import type { CharacterListResponse, EventDetail, EventListResponse, NarrativeScope } from "@/lib/types";

export function GlobalTimeline({ bookId }: { bookId: number }) {
  const [characterId, setCharacterId] = useState("");
  const [majorOnly, setMajorOnly] = useState(false);
  const [narrativeScope, setNarrativeScope] = useState<"" | NarrativeScope>("");
  const eventPath = `/api/books/${bookId}/events${characterId ? `?character_id=${characterId}` : ""}`;
  const events = useApiQuery<EventListResponse>(eventPath);
  const characters = useApiQuery<CharacterListResponse>(`/api/books/${bookId}/characters`);
  const filtered = useMemo(
    () => (events.data?.items ?? []).filter(
      (event) => (!majorOnly || event.importance >= 4) && (!narrativeScope || event.narrative_scope === narrativeScope),
    ),
    [events.data?.items, majorOnly, narrativeScope],
  );
  const groups = groupEvents(filtered);
  const error = events.error || characters.error;

  return (
    <main className="page-shell py-9 lg:py-12">
      <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
        <div><p className="eyebrow">Global event timeline</p><h2 className="mt-2 font-serif text-3xl font-semibold">全书事件线</h2><p className="mt-3 max-w-2xl text-sm leading-7 text-muted">按章节追踪关键行动，筛选高重要度事件或某位人物的完整轨迹。</p></div>
        <Card className="flex flex-col gap-3 p-3 sm:flex-row sm:items-center">
          <span className="flex items-center gap-2 px-2 text-xs font-semibold text-muted"><Filter className="size-4" />筛选</span>
          <select aria-label="按人物筛选" value={characterId} onChange={(event) => setCharacterId(event.target.value)} className="h-9 rounded-lg border bg-white px-3 text-sm">
            <option value="">全部人物</option>
            {characters.data?.items.map((character) => <option key={character.id} value={character.id}>{character.canonical_name}</option>)}
          </select>
          <select aria-label="按叙事层筛选" value={narrativeScope} onChange={(event) => setNarrativeScope(event.target.value as "" | NarrativeScope)} className="h-9 rounded-lg border bg-white px-3 text-sm">
            <option value="">全部叙事层</option>
            <option value="frame">主线</option>
            <option value="embedded">书中书</option>
            <option value="paratext">序言/评论</option>
          </select>
          <Button type="button" size="sm" variant={majorOnly ? "default" : "outline"} onClick={() => setMajorOnly((value) => !value)}>
            <ListFilter className="size-3.5" />重要度 ≥ 4
          </Button>
        </Card>
      </div>

      <div className="mt-9">
        {events.loading || characters.loading ? <LoadingGrid count={4} /> : null}
        {error ? <ErrorState error={error} retry={() => { events.refetch(); characters.refetch(); }} /> : null}
        {!events.loading && !error && groups.length === 0 ? <EmptyState title="没有匹配事件" description="调整人物或重要度筛选条件。" /> : null}
        {groups.length ? (
          <div className="space-y-9">
            {groups.map(([chapterNumber, chapterEvents]) => (
              <section key={chapterNumber} className="grid gap-4 md:grid-cols-[8.5rem_1fr]">
                <div className="md:pt-1"><p className="eyebrow">Chapter</p><p className="mt-1 font-serif text-2xl font-semibold">第 {chapterNumber} 章</p><p className="mt-1 truncate text-xs text-muted">{chapterEvents[0].chapter.title}</p></div>
                <div className="relative space-y-3 border-l pl-5 before:absolute before:-left-[4px] before:top-4 before:size-[7px] before:rounded-full before:bg-accent">
                  {chapterEvents.map((event) => <EventCard key={event.id} event={event} />)}
                </div>
              </section>
            ))}
          </div>
        ) : null}
      </div>
    </main>
  );
}

export function groupEvents(events: EventDetail[]): [number, EventDetail[]][] {
  const groups = new Map<number, EventDetail[]>();
  for (const event of events) {
    const chapterEvents = groups.get(event.chapter.chapter_number) ?? [];
    chapterEvents.push(event);
    groups.set(event.chapter.chapter_number, chapterEvents);
  }
  return [...groups.entries()].sort(([left], [right]) => left - right);
}
