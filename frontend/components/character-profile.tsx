"use client";

import Link from "next/link";
import { ArrowLeft, ArrowRight, BookOpen, Link2, Network, UserRound } from "lucide-react";
import { EventCard } from "@/components/event-card";
import { EmptyState, ErrorState, LoadingGrid } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useApiQuery } from "@/hooks/use-api-query";
import { relationshipLabels } from "@/lib/format";
import type { CharacterDetail, CharacterTimelineResponse, RelationshipGraphResponse } from "@/lib/types";

export function CharacterProfile({ characterId }: { characterId: number }) {
  const character = useApiQuery<CharacterDetail>(`/api/characters/${characterId}`);
  const timeline = useApiQuery<CharacterTimelineResponse>(`/api/characters/${characterId}/timeline`);
  const graph = useApiQuery<RelationshipGraphResponse>(character.data ? `/api/books/${character.data.novel_id}/relationships` : null);
  const error = character.error || timeline.error || graph.error;
  const relationships = graph.data?.edges.filter((edge) => edge.source === characterId || edge.target === characterId) ?? [];
  const names = new Map(graph.data?.nodes.map((node) => [node.id, node.label]) ?? []);

  if (character.loading || timeline.loading) return <main className="page-shell py-10"><LoadingGrid count={3} /></main>;
  if (error) return <main className="page-shell py-10"><ErrorState error={error} /></main>;
  if (!character.data) return null;

  return (
    <main className="page-shell py-9 lg:py-12">
      <Button asChild variant="ghost" size="sm" className="-ml-3 mb-6"><Link href={`/books/${character.data.novel_id}/characters`}><ArrowLeft className="size-4" />返回人物列表</Link></Button>
      <section className="grid gap-6 lg:grid-cols-[20rem_minmax(0,1fr)] lg:items-start">
        <aside className="space-y-4 lg:sticky lg:top-24">
          <Card className="p-6">
            <span className="grid size-14 place-items-center rounded-full bg-primary/10 text-primary"><UserRound className="size-7" /></span>
            <p className="eyebrow mt-6">Character profile</p>
            <h1 className="mt-2 font-serif text-3xl font-semibold">{character.data.canonical_name}</h1>
            {character.data.aliases.length ? <div className="mt-4 flex flex-wrap gap-1.5">{character.data.aliases.map((alias) => <Badge key={alias} variant="accent">{alias}</Badge>)}</div> : null}
            <p className="mt-5 text-sm leading-7 text-muted">{character.data.description || "暂无人物描述。"}</p>
            <dl className="mt-6 space-y-3 border-t pt-5 text-sm">
              <div className="flex justify-between gap-4"><dt className="text-muted">首次登场</dt><dd className="font-semibold">{character.data.first_appearance ? `第 ${character.data.first_appearance.chapter_number} 章` : "未知"}</dd></div>
              <div className="flex justify-between gap-4"><dt className="text-muted">相关事件</dt><dd className="font-semibold">{character.data.event_count}</dd></div>
              <div className="flex justify-between gap-4"><dt className="text-muted">人物关系</dt><dd className="font-semibold">{character.data.relationship_count}</dd></div>
            </dl>
          </Card>

          <Card className="p-5">
            <div className="flex items-center gap-2"><Network className="size-4 text-accent" /><h2 className="font-serif text-lg font-semibold">明确关系</h2></div>
            <div className="mt-4 space-y-3">
              {relationships.length ? relationships.map((edge) => {
                const peerId = edge.source === characterId ? edge.target : edge.source;
                return (
                  <Link key={edge.id} href={`/characters/${peerId}`} className="block rounded-lg bg-muted-soft/70 p-3 text-sm hover:bg-muted-soft">
                    <span className="font-semibold">{names.get(peerId) ?? `人物 ${peerId}`}</span>
                    <span className="mt-1 block text-xs text-muted">{relationshipLabels[edge.relationship_type]} · 第 {edge.chapter.chapter_number} 章</span>
                  </Link>
                );
              }) : <p className="text-sm text-muted">暂无明确关系记录。</p>}
            </div>
            <Button asChild variant="ghost" size="sm" className="mt-3 w-full"><Link href={`/books/${character.data.novel_id}/relationships`}>查看关系图 <ArrowRight className="size-3.5" /></Link></Button>
          </Card>
        </aside>

        <section>
          <div className="mb-6"><p className="eyebrow">Across the chapters</p><h2 className="mt-2 font-serif text-3xl font-semibold">人物时间线</h2><p className="mt-3 text-sm leading-7 text-muted">按章节顺序整理与 {character.data.canonical_name} 相关的客观事件。</p></div>
          {timeline.data?.events.length ? (
            <div className="relative space-y-5 before:absolute before:bottom-6 before:left-[1.05rem] before:top-6 before:w-px before:bg-border">
              {timeline.data.events.map((event) => (
                <div key={event.id} className="relative grid grid-cols-[2.1rem_1fr] gap-4">
                  <span className="relative z-10 mt-5 grid size-9 place-items-center rounded-full border bg-paper font-serif text-xs font-bold text-primary">{event.chapter.chapter_number}</span>
                  <EventCard event={event} />
                </div>
              ))}
            </div>
          ) : <EmptyState title="尚无人物事件" description="该人物暂未关联到可追溯事件。" />}

          {character.data.first_appearance ? (
            <div className="mt-8 flex flex-wrap gap-3">
              <Button asChild variant="outline"><Link href={`/books/${character.data.novel_id}/chapters/${character.data.first_appearance.id}`}><BookOpen className="size-4" />阅读首次登场章节</Link></Button>
              <Button asChild variant="ghost"><Link href={`/books/${character.data.novel_id}/timeline`}><Link2 className="size-4" />全书事件线</Link></Button>
            </div>
          ) : null}
        </section>
      </section>
    </main>
  );
}
