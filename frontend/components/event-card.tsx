import Link from "next/link";
import { ArrowUpRight, BookText, Quote } from "lucide-react";
import { Importance } from "@/components/importance";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import type { EventDetail } from "@/lib/types";
import { cn } from "@/lib/utils";

export function EventCard({ event, compact = false }: { event: EventDetail; compact?: boolean }) {
  return (
    <Card className={cn("p-5", compact && "p-4")}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline">第 {event.chapter.chapter_number} 章</Badge>
            <Badge variant={event.narrative_scope === "embedded" ? "accent" : "outline"}>
              {event.narrative_scope === "frame" ? "主线" : event.narrative_scope === "paratext" ? "序言/评论" : `书中书${event.narrative_work ? `《${event.narrative_work}》` : ""}`}
            </Badge>
            <Importance value={event.importance} compact />
          </div>
          <h3 className={cn("mt-3 font-serif font-semibold", compact ? "text-lg" : "text-xl")}>{event.title}</h3>
        </div>
        <ButtonLink event={event} iconOnly />
      </div>
      <p className="mt-2 text-sm leading-6 text-muted">{event.description}</p>
      {event.characters.length ? (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {event.characters.map((character) => (
            <Link key={character.id} href={`/characters/${character.id}`} className="rounded-full bg-muted-soft px-2.5 py-1 text-xs font-medium hover:text-primary">
              {character.canonical_name}
            </Link>
          ))}
        </div>
      ) : null}
      {!compact ? (
        <blockquote className="mt-4 border-l-2 border-accent/45 pl-3 text-xs italic leading-6 text-muted">
          <Quote className="mr-1 inline size-3" />{event.evidence}
        </blockquote>
      ) : null}
    </Card>
  );
}

function ButtonLink({ event, iconOnly }: { event: EventDetail; iconOnly?: boolean }) {
  return (
    <Link
      href={`/books/${event.novel_id}/chapters/${event.chapter.id}?event=${event.id}`}
      className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border bg-white px-2.5 py-2 text-xs font-semibold text-primary hover:border-primary/40"
      aria-label={`查看 ${event.title} 的原文证据`}
    >
      <BookText className="size-3.5" />
      {!iconOnly ? "查看原文" : null}
      <ArrowUpRight className="size-3" />
    </Link>
  );
}
