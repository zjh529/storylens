"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, Search, UserRound } from "lucide-react";
import { EmptyState, ErrorState, LoadingGrid } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useApiQuery } from "@/hooks/use-api-query";
import type { CharacterListResponse, NarrativeScope } from "@/lib/types";

export function CharactersScreen({ bookId }: { bookId: number }) {
  const characters = useApiQuery<CharacterListResponse>(`/api/books/${bookId}/characters`);
  const [query, setQuery] = useState("");
  const [narrativeScope, setNarrativeScope] = useState<"" | NarrativeScope>("");
  const filtered = useMemo(() => {
    const key = query.trim().toLocaleLowerCase();
    return (characters.data?.items ?? []).filter((character) =>
      (!narrativeScope || character.narrative_scope === narrativeScope)
      && (!key || [character.canonical_name, ...character.aliases].some((name) => name.toLocaleLowerCase().includes(key))),
    );
  }, [characters.data?.items, narrativeScope, query]);

  return (
    <main className="page-shell py-9 lg:py-12">
      <div className="flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
        <div><p className="eyebrow">Character index</p><h2 className="mt-2 font-serif text-3xl font-semibold">人物档案</h2><p className="mt-3 text-sm leading-7 text-muted">搜索规范名或别名，进入人物页查看跨章节行动轨迹。</p></div>
        <div className="flex w-full gap-2 sm:max-w-lg">
          <select aria-label="按叙事层筛选人物" value={narrativeScope} onChange={(event) => setNarrativeScope(event.target.value as "" | NarrativeScope)} className="h-10 rounded-lg border bg-white px-3 text-sm">
            <option value="">全部叙事层</option><option value="frame">主线</option><option value="embedded">书中书</option><option value="paratext">序言/评论</option>
          </select>
          <label className="relative block min-w-0 flex-1">
            <Search className="absolute left-3 top-3 size-4 text-muted" />
            <Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="搜索人物或别名" className="pl-9" />
          </label>
        </div>
      </div>

      <div className="mt-8">
        {characters.loading ? <LoadingGrid count={6} /> : null}
        {characters.error ? <ErrorState error={characters.error} retry={characters.refetch} /> : null}
        {!characters.loading && !characters.error && filtered.length === 0 ? <EmptyState title={query ? "没有匹配的人物" : "尚未提取人物"} description={query ? "试试更短的名字或人物别名。" : "处理完成后，人物档案会出现在这里。"} /> : null}
        {filtered.length ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {filtered.map((character) => (
              <Card key={character.id} className="group flex flex-col p-5 transition hover:-translate-y-0.5 hover:border-primary/35">
                <div className="flex items-start justify-between gap-3">
                  <span className="grid size-10 place-items-center rounded-full bg-primary/10 text-primary"><UserRound className="size-5" /></span>
                  <Badge variant="outline">{character.event_count} 个事件</Badge>
                </div>
                <h3 className="mt-4 font-serif text-xl font-semibold">{character.canonical_name}</h3>
                <div className="mt-2"><Badge variant={character.narrative_scope === "embedded" ? "accent" : "outline"}>{character.narrative_scope === "frame" ? "主线" : character.narrative_scope === "paratext" ? "序言/评论" : `书中书${character.narrative_work ? `《${character.narrative_work}》` : ""}`}</Badge></div>
                {character.aliases.length ? <p className="mt-1 text-xs text-accent">又名：{character.aliases.join("、")}</p> : <p className="mt-1 text-xs text-muted">无已知别名</p>}
                <p className="mt-3 line-clamp-3 flex-1 text-sm leading-6 text-muted">{character.description || "暂无人物描述。"}</p>
                <div className="mt-4 flex items-center justify-between border-t pt-4 text-xs text-muted">
                  <span>{character.first_appearance ? `初登场：第 ${character.first_appearance.chapter_number} 章` : "首次登场未知"}</span>
                  <Link href={`/characters/${character.id}`} className="flex items-center gap-1 font-semibold text-primary">人物轨迹 <ArrowRight className="size-3.5" /></Link>
                </div>
              </Card>
            ))}
          </div>
        ) : null}
      </div>
    </main>
  );
}
