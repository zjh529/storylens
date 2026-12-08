import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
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
          <h3 className={cn("mt-3 font-serif font-semibold tracking-tight", compact ? "text-lg" : "text-xl")}>{event.title}</h3>
        </div>
        <EvidenceLink event={event} />
      </div>
      <p className="mt-2 text-sm leading-6 text-muted">{event.description}</p>
      {event.characters.length ? (
        <p className="mt-3 flex flex-wrap gap-x-3 gap-y-1">
          {event.characters.map((character) => (
            <Link key={character.id} href={`/characters/${character.id}`} className="font-serif text-sm hover:text-accent">
              {character.canonical_name}
            </Link>
          ))}
        </p>
      ) : null}
      {!compact ? (
        <blockquote className="mt-4 border-l border-accent/55 pl-3 font-serif text-sm leading-7 text-foreground/80">
          {event.evidence}
        </blockquote>
      ) : null}
    </Card>
  );
}

function EvidenceLink({ event }: { event: EventDetail }) {
  return (
    <Link
      href={`/books/${event.novel_id}/chapters/${event.chapter.id}?event=${event.id}`}
      className="inline-flex shrink-0 items-center gap-1 font-serif text-sm text-accent hover:underline"
      aria-label={`查看 ${event.title} 的原文证据`}
    >
      原文
      <ArrowUpRight className="size-3.5" />
    </Link>
  );
}
