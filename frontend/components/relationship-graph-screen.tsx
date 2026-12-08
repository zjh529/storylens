"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Background,
  Controls,
  Handle,
  MiniMap,
  Panel,
  Position,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Edge,
  type Node,
  type NodeProps,
  type ReactFlowInstance,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  ArrowUpRight,
  CircleHelp,
  Focus,
  MousePointer2,
  Network,
  Quote,
  Search,
  UsersRound,
} from "lucide-react";
import { EmptyState, ErrorState, LoadingGrid } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useApiQuery } from "@/hooks/use-api-query";
import { chapterEvidenceHref, relationshipLabels } from "@/lib/format";
import type {
  RelationshipEdge,
  RelationshipGraphResponse,
  RelationshipNode,
  RelationshipType,
  NarrativeScope,
} from "@/lib/types";

type GraphScope = "core" | "extended" | "all";
type NodeTone = "normal" | "primary" | "neighbor" | "dimmed";
type PersonNodeData = { label: string; degree: number; tone: NodeTone };
type StoryEdgeData = {
  relationship: RelationshipEdge;
  occurrenceCount: number;
  color: string;
};
type PersonFlowNode = Node<PersonNodeData, "person">;
type StoryFlowEdge = Edge<StoryEdgeData>;
type SelectedRelationship = Pick<StoryEdgeData, "relationship" | "occurrenceCount">;

const scopeLimits: Record<GraphScope, number> = {
  core: 36,
  extended: 80,
  all: Number.POSITIVE_INFINITY,
};

const relationshipColors: Record<RelationshipType, string> = {
  family: "#9b5b42",
  romantic: "#b94f69",
  friend: "#3d7a68",
  enemy: "#8e3e38",
  colleague: "#58748b",
  other: "#88765f",
};

const nodeTypes = { person: PersonNode };

export function RelationshipGraphScreen({ bookId }: { bookId: number }) {
  const router = useRouter();
  const graph = useApiQuery<RelationshipGraphResponse>(`/api/books/${bookId}/relationships`);
  const [scope, setScope] = useState<GraphScope>("core");
  const [narrativeScope, setNarrativeScope] = useState<"" | NarrativeScope>("");
  const [query, setQuery] = useState("");
  const [pinnedNodeId, setPinnedNodeId] = useState<number | null>(null);
  const [selectedNodeId, setSelectedNodeId] = useState<number | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<SelectedRelationship | null>(null);
  const [flowInstance, setFlowInstance] = useState<ReactFlowInstance<PersonFlowNode, StoryFlowEdge> | null>(null);

  const scopedGraph = useMemo(() => {
    if (!graph.data || !narrativeScope) return graph.data;
    const nodes = graph.data.nodes.filter((node) => node.narrative_scope === narrativeScope);
    const ids = new Set(nodes.map((node) => node.id));
    return {
      nodes,
      edges: graph.data.edges.filter(
        (edge) => edge.narrative_scope === narrativeScope && ids.has(edge.source) && ids.has(edge.target),
      ),
    };
  }, [graph.data, narrativeScope]);
  const flow = useMemo(
    () => buildFlow(scopedGraph, scopeLimits[scope], pinnedNodeId),
    [pinnedNodeId, scope, scopedGraph],
  );
  const [nodes, setNodes, onNodesChange] = useNodesState<PersonFlowNode>(flow.nodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState<StoryFlowEdge>(flow.edges);
  const names = useMemo(
    () => new Map(graph.data?.nodes.map((node) => [node.id, node.label]) ?? []),
    [graph.data?.nodes],
  );
  const selectedNode = useMemo(
    () => graph.data?.nodes.find((node) => node.id === selectedNodeId) ?? null,
    [graph.data?.nodes, selectedNodeId],
  );
  const selectedNodeRelationships = useMemo(
    () => selectedNodeId === null
      ? []
      : (graph.data?.edges.filter(
          (edge) => edge.source === selectedNodeId || edge.target === selectedNodeId,
        ) ?? []),
    [graph.data?.edges, selectedNodeId],
  );

  useEffect(() => {
    setNodes(flow.nodes);
    setEdges(flow.edges);
    const frame = window.requestAnimationFrame(() => {
      void flowInstance?.fitView({ padding: 0.2, duration: 450, maxZoom: 1.1 });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [flow, flowInstance, setEdges, setNodes]);

  useEffect(() => {
    const neighbors = new Set<string>();
    if (selectedNodeId !== null) {
      for (const edge of flow.edges) {
        if (edge.source === String(selectedNodeId)) neighbors.add(edge.target);
        if (edge.target === String(selectedNodeId)) neighbors.add(edge.source);
      }
    }

    setNodes((current) => current.map((node) => {
      let tone: NodeTone = "normal";
      if (selectedNodeId !== null) {
        tone = node.id === String(selectedNodeId)
          ? "primary"
          : neighbors.has(node.id) ? "neighbor" : "dimmed";
      }
      return { ...node, data: { ...node.data, tone } };
    }));
    setEdges((current) => current.map((edge) => {
      const isSelected = edge.id === String(selectedEdge?.relationship.id ?? "");
      const isNeighbor = selectedNodeId === null
        || edge.source === String(selectedNodeId)
        || edge.target === String(selectedNodeId);
      return {
        ...edge,
        label: isSelected
          ? `${relationshipLabels[edge.data!.relationship.relationship_type]}${edge.data!.occurrenceCount > 1 ? ` ×${edge.data!.occurrenceCount}` : ""}`
          : undefined,
        animated: isSelected,
        style: {
          stroke: edge.data!.color,
          strokeWidth: isSelected ? 3.4 : isNeighbor ? 2 : 1.4,
          opacity: isSelected ? 1 : isNeighbor ? 0.56 : 0.08,
        },
        labelStyle: { fill: "#243b33", fontSize: 12, fontWeight: 750 },
        labelBgStyle: { fill: "#fffdf8", fillOpacity: 0.96 },
        labelBgPadding: [7, 4] as [number, number],
        labelBgBorderRadius: 7,
      };
    }));
  }, [flow.edges, selectedEdge, selectedNodeId, setEdges, setNodes]);

  function changeScope(nextScope: GraphScope) {
    setScope(nextScope);
    setPinnedNodeId(null);
    setSelectedNodeId(null);
    setSelectedEdge(null);
  }

  function focusCharacter() {
    const normalized = query.trim().toLocaleLowerCase("zh-CN");
    if (!normalized || !graph.data) return;
    const match = graph.data.nodes.find(
      (node) => node.label.toLocaleLowerCase("zh-CN") === normalized,
    ) ?? graph.data.nodes.find(
      (node) => node.label.toLocaleLowerCase("zh-CN").includes(normalized),
    );
    if (!match) return;

    setPinnedNodeId(match.id);
    setNarrativeScope(match.narrative_scope);
    setSelectedNodeId(match.id);
    setSelectedEdge(null);
    setQuery(match.label);
    window.setTimeout(() => {
      void flowInstance?.fitView({
        nodes: [{ id: String(match.id) }],
        padding: 2.4,
        duration: 550,
        maxZoom: 1.15,
      });
    }, 80);
  }

  return (
    <main className="page-shell py-9 lg:py-12">
      <div className="mb-7">
        <p className="eyebrow">Relationship network</p>
        <h2 className="mt-2 font-serif text-3xl font-semibold">人物关系图</h2>
        <p className="mt-3 max-w-3xl text-sm leading-7 text-muted">
          单击人物聚焦关系，双击进入人物档案；拖动画布或人物调整视图，点击连线查看原文证据。
        </p>
      </div>
      {graph.loading ? <LoadingGrid count={2} /> : null}
      {graph.error ? <ErrorState error={graph.error} retry={graph.refetch} /> : null}
      {graph.data?.nodes.length === 0 ? (
        <EmptyState title="尚无人物关系" description="人物节点和明确关系会在作品处理后出现在这里。" />
      ) : null}
      {graph.data?.nodes.length ? (
        <>
          <Card className="mb-4 flex flex-col gap-3 p-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap gap-2" aria-label="关系图显示范围">
              {([
                ["core", "核心人物"],
                ["extended", "更多人物"],
                ["all", "全部人物"],
              ] as const).map(([value, label]) => (
                <Button
                  key={value}
                  type="button"
                  size="sm"
                  variant={scope === value ? "default" : "ghost"}
                  onClick={() => changeScope(value)}
                >
                  {label}
                </Button>
              ))}
            </div>
            <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row">
              <select
                aria-label="按叙事层筛选关系"
                value={narrativeScope}
                onChange={(event) => {
                  setNarrativeScope(event.target.value as "" | NarrativeScope);
                  setPinnedNodeId(null);
                  setSelectedNodeId(null);
                  setSelectedEdge(null);
                }}
                className="h-10 rounded-lg border bg-white px-3 text-sm"
              >
                <option value="">全部叙事层</option>
                <option value="frame">主线</option>
                <option value="embedded">书中书</option>
                <option value="paratext">序言/评论</option>
              </select>
              <form
              className="flex w-full gap-2 sm:w-auto"
              onSubmit={(event) => { event.preventDefault(); focusCharacter(); }}
            >
              <div className="relative min-w-0 flex-1 sm:w-56">
                <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
                <Input
                  aria-label="搜索人物"
                  list={`relationship-characters-${bookId}`}
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="搜索并定位人物"
                  className="pl-9"
                />
                <datalist id={`relationship-characters-${bookId}`}>
                  {graph.data.nodes.map((node) => <option key={node.id} value={node.label} />)}
                </datalist>
              </div>
              <Button type="submit" size="sm" className="h-10" disabled={!query.trim()}>
                <Focus className="size-4" />定位
              </Button>
              </form>
            </div>
          </Card>

          <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_19rem]">
            <Card className="relative h-[36rem] overflow-hidden border-primary/15 bg-[#f7f4ec] shadow-[0_18px_50px_rgba(39,55,47,.08)] sm:h-[44rem]">
              <ReactFlow<PersonFlowNode, StoryFlowEdge>
                nodes={nodes}
                edges={edges}
                nodeTypes={nodeTypes}
                onNodesChange={onNodesChange}
                onEdgesChange={onEdgesChange}
                onInit={setFlowInstance}
                fitView
                fitViewOptions={{ padding: 0.2, maxZoom: 1.1 }}
                minZoom={0.24}
                maxZoom={1.8}
                nodesConnectable={false}
                edgesReconnectable={false}
                elevateEdgesOnSelect
                onlyRenderVisibleElements
                panOnScroll
                zoomOnDoubleClick={false}
                onPaneClick={() => { setSelectedNodeId(null); setSelectedEdge(null); }}
                onNodeClick={(_, node) => { setSelectedNodeId(Number(node.id)); setSelectedEdge(null); }}
                onNodeDoubleClick={(_, node) => router.push(`/characters/${node.id}`)}
                onEdgeClick={(_, edge) => {
                  if (!edge.data) return;
                  setSelectedNodeId(null);
                  setSelectedEdge({
                    relationship: edge.data.relationship,
                    occurrenceCount: edge.data.occurrenceCount,
                  });
                }}
                proOptions={{ hideAttribution: true }}
              >
                <Background color="#d8d2c5" gap={24} size={1} />
                <Controls position="bottom-left" showInteractive={false} />
                <MiniMap
                  position="bottom-right"
                  pannable
                  zoomable
                  nodeColor={(node) => node.data?.tone === "primary" ? "#285b49" : "#b9c9c1"}
                  maskColor="rgba(247, 244, 236, .76)"
                  className="!border !border-border !bg-white/90"
                />
                <Panel position="top-left" className="!m-3">
                  <div className="rounded-full border border-white/80 bg-white/90 px-3 py-1.5 text-[11px] font-semibold text-muted shadow-sm backdrop-blur">
                    {nodes.length} 人物 · {edges.length} 组关系
                  </div>
                </Panel>
                <Panel position="top-right" className="!m-3 hidden sm:block">
                  <div className="flex items-center gap-1.5 rounded-full border border-white/80 bg-white/90 px-3 py-1.5 text-[11px] text-muted shadow-sm backdrop-blur">
                    <MousePointer2 className="size-3.5" />滚轮平移 · Ctrl/⌘ + 滚轮缩放
                  </div>
                </Panel>
              </ReactFlow>
            </Card>

            <aside>
              {selectedEdge ? (
                <RelationshipDetails bookId={bookId} names={names} selected={selectedEdge} />
              ) : selectedNode ? (
                <CharacterDetails
                  node={selectedNode}
                  relationships={selectedNodeRelationships}
                  names={names}
                  onSelectRelationship={(relationship) => {
                    setSelectedNodeId(null);
                    setSelectedEdge({ relationship, occurrenceCount: 1 });
                  }}
                />
              ) : (
                <Card className="p-6 text-center lg:sticky lg:top-24">
                  <Network className="mx-auto size-8 text-primary" />
                  <h3 className="mt-4 font-serif text-lg font-semibold">探索人物关系</h3>
                  <p className="mt-2 text-sm leading-6 text-muted">
                    先从核心人物开始。单击人物突出其关系网，点击连线查看详情。
                  </p>
                  <div className="mt-5 flex items-center justify-center gap-2 text-xs text-muted">
                    <UsersRound className="size-4" />{graph.data.nodes.length} 人物 · {graph.data.edges.length} 条记录
                  </div>
                  <div className="mt-5 rounded-xl bg-muted-soft/70 p-3 text-left text-xs leading-6 text-muted">
                    <span className="font-semibold text-foreground">为什么默认只显示核心人物？</span><br />
                    减少视觉噪音，并让人物和短关系线保持可读；仍可在上方切换完整图谱。
                  </div>
                </Card>
              )}
            </aside>
          </div>
        </>
      ) : null}
    </main>
  );
}

function PersonNode({ data, selected }: NodeProps<PersonFlowNode>) {
  return (
    <div
      className="relationship-person-node"
      data-tone={selected ? "primary" : data.tone}
      title={`${data.label} · ${data.degree} 条关系（双击打开档案）`}
    >
      <Handle type="target" position={Position.Left} className="!size-1 !border-0 !bg-transparent" />
      <span className="relationship-person-avatar" aria-hidden="true">{data.label.slice(0, 1)}</span>
      <span className="min-w-0">
        <span className="block truncate font-serif text-[15px] font-bold leading-5">{data.label}</span>
        <span className="block text-[10px] font-medium text-muted">{data.degree} 条关系</span>
      </span>
      <Handle type="source" position={Position.Right} className="!size-1 !border-0 !bg-transparent" />
    </div>
  );
}

function RelationshipDetails({ bookId, names, selected }: {
  bookId: number;
  names: Map<number, string>;
  selected: SelectedRelationship;
}) {
  const relationship = selected.relationship;
  return (
    <Card className="p-5 lg:sticky lg:top-24">
      <div className="flex items-center justify-between gap-3">
        <Badge variant="accent">{relationshipLabels[relationship.relationship_type]}</Badge>
        {selected.occurrenceCount > 1 ? (
          <span className="text-[11px] font-semibold text-muted">共 {selected.occurrenceCount} 次记录</span>
        ) : null}
      </div>
      <h3 className="mt-4 font-serif text-xl font-semibold">
        {names.get(relationship.source)} <span className="text-muted">—</span> {names.get(relationship.target)}
      </h3>
      <p className="mt-3 text-sm leading-7 text-muted">{relationship.description}</p>
      <div className="mt-5 border-t pt-4">
        <p className="text-xs font-semibold text-muted">
          第 {relationship.chapter.chapter_number} 章 · {relationship.chapter.title}
        </p>
        {relationship.evidence ? (
          <blockquote className="mt-3 flex gap-2 text-xs italic leading-6 text-accent">
            <Quote className="mt-1 size-3 shrink-0" />{relationship.evidence}
          </blockquote>
        ) : <p className="mt-3 text-xs text-muted">此关系没有直接证据摘录。</p>}
        <Link
          href={chapterEvidenceHref(bookId, relationship.chapter.id, relationship)}
          className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-primary"
        >
          阅读对应章节 <ArrowUpRight className="size-3" />
        </Link>
      </div>
    </Card>
  );
}

function CharacterDetails({ node, relationships, names, onSelectRelationship }: {
  node: RelationshipNode;
  relationships: RelationshipEdge[];
  names: Map<number, string>;
  onSelectRelationship: (relationship: RelationshipEdge) => void;
}) {
  return (
    <Card className="p-5 lg:sticky lg:top-24">
      <p className="text-[11px] font-bold uppercase tracking-[.14em] text-accent">Character focus</p>
      <h3 className="mt-2 font-serif text-2xl font-semibold">{node.label}</h3>
      {node.aliases.length ? <p className="mt-1 text-xs text-muted">别名：{node.aliases.join("、")}</p> : null}
      <p className="mt-4 text-sm leading-7 text-muted">{node.description || "暂无人物简介。"}</p>
      <Button asChild className="mt-4 w-full" size="sm">
        <Link href={`/characters/${node.id}`}>打开人物档案 <ArrowUpRight className="size-3.5" /></Link>
      </Button>
      <div className="mt-5 border-t pt-4">
        <div className="flex items-center justify-between">
          <p className="text-xs font-semibold">直接关系</p>
          <span className="text-[11px] text-muted">{relationships.length} 条记录</span>
        </div>
        <div className="mt-3 space-y-2">
          {relationships.slice(0, 6).map((relationship) => {
            const counterpart = relationship.source === node.id ? relationship.target : relationship.source;
            return (
              <button
                key={relationship.id}
                type="button"
                onClick={() => onSelectRelationship(relationship)}
                className="flex w-full items-center justify-between gap-3 rounded-lg bg-muted-soft/65 px-3 py-2 text-left text-xs transition hover:bg-muted-soft"
              >
                <span className="truncate font-semibold">{names.get(counterpart)}</span>
                <span className="shrink-0 text-muted">{relationshipLabels[relationship.relationship_type]}</span>
              </button>
            );
          })}
          {relationships.length === 0 ? (
            <p className="flex gap-2 text-xs leading-5 text-muted"><CircleHelp className="size-4 shrink-0" />当前数据中暂无直接关系。</p>
          ) : null}
        </div>
      </div>
    </Card>
  );
}

function buildFlow(
  graph: RelationshipGraphResponse | null,
  limit: number,
  pinnedNodeId: number | null,
): { nodes: PersonFlowNode[]; edges: StoryFlowEdge[] } {
  if (!graph) return { nodes: [], edges: [] };
  const degree = new Map(graph.nodes.map((node) => [node.id, 0]));
  for (const { relationship: edge } of groupRelationships(graph.edges)) {
    degree.set(edge.source, (degree.get(edge.source) ?? 0) + 1);
    degree.set(edge.target, (degree.get(edge.target) ?? 0) + 1);
  }

  const rankedNodes = [...graph.nodes].sort((left, right) => {
    const difference = (degree.get(right.id) ?? 0) - (degree.get(left.id) ?? 0);
    return difference || left.id - right.id;
  });
  const visibleNodes = Number.isFinite(limit) ? rankedNodes.slice(0, limit) : rankedNodes;

  if (pinnedNodeId !== null && !visibleNodes.some((node) => node.id === pinnedNodeId)) {
    const pinnedNode = graph.nodes.find((node) => node.id === pinnedNodeId);
    if (pinnedNode) {
      const neighborIds = graph.edges
        .filter((edge) => edge.source === pinnedNodeId || edge.target === pinnedNodeId)
        .map((edge) => edge.source === pinnedNodeId ? edge.target : edge.source)
        .sort((left, right) => (degree.get(right) ?? 0) - (degree.get(left) ?? 0));
      const priorityIds = new Set([pinnedNodeId, ...neighborIds.slice(0, 12)]);
      const priorityNodes = rankedNodes.filter((node) => priorityIds.has(node.id));
      const remainder = rankedNodes.filter((node) => !priorityIds.has(node.id));
      visibleNodes.splice(0, visibleNodes.length, ...[...priorityNodes, ...remainder].slice(0, limit));
    }
  }

  const visibleIds = new Set(visibleNodes.map((node) => node.id));
  const groupedEdges = groupRelationships(
    graph.edges.filter((edge) => visibleIds.has(edge.source) && visibleIds.has(edge.target)),
  );
  const positions = compactForceLayout(visibleNodes, groupedEdges, degree);
  const nodes: PersonFlowNode[] = visibleNodes.map((node) => ({
    id: String(node.id),
    type: "person",
    position: positions.get(node.id) ?? { x: 0, y: 0 },
    data: { label: node.label, degree: degree.get(node.id) ?? 0, tone: "normal" },
    draggable: true,
    selectable: true,
  }));
  const edges: StoryFlowEdge[] = groupedEdges.map(({ relationship, occurrenceCount }) => {
    const sourceX = positions.get(relationship.source)?.x ?? 0;
    const targetX = positions.get(relationship.target)?.x ?? 0;
    const source = sourceX <= targetX ? relationship.source : relationship.target;
    const target = sourceX <= targetX ? relationship.target : relationship.source;
    const color = relationshipColors[relationship.relationship_type];
    return {
      id: String(relationship.id),
      source: String(source),
      target: String(target),
      data: { relationship, occurrenceCount, color },
      type: "default",
      ariaLabel: `${namesForEdge(graph, relationship)}，${relationshipLabels[relationship.relationship_type]}`,
      style: { stroke: color, strokeWidth: 1.4, opacity: 0.56 },
      interactionWidth: 22,
    };
  });
  return { nodes, edges };
}

function groupRelationships(edges: RelationshipEdge[]) {
  const groups = new Map<string, RelationshipEdge[]>();
  for (const edge of edges) {
    const pair = [edge.source, edge.target].sort((left, right) => left - right);
    const key = `${pair[0]}:${pair[1]}:${edge.relationship_type}`;
    const group = groups.get(key) ?? [];
    group.push(edge);
    groups.set(key, group);
  }
  return [...groups.values()].map((group) => ({
    relationship: group.sort(
      (left, right) => left.chapter.chapter_number - right.chapter.chapter_number,
    )[0],
    occurrenceCount: group.length,
  }));
}

function compactForceLayout(
  nodes: RelationshipNode[],
  edges: { relationship: RelationshipEdge; occurrenceCount: number }[],
  degree: Map<number, number>,
) {
  const count = nodes.length;
  const positions = nodes.map((node, index) => {
    const angle = index * Math.PI * (3 - Math.sqrt(5));
    const radius = 34 * Math.sqrt(index);
    const hubFactor = 1 / Math.max(1, Math.log2((degree.get(node.id) ?? 0) + 2));
    return { x: Math.cos(angle) * radius * hubFactor, y: Math.sin(angle) * radius * hubFactor };
  });
  const velocities = nodes.map(() => ({ x: 0, y: 0 }));
  const indexById = new Map(nodes.map((node, index) => [node.id, index]));
  const springs = edges.flatMap(({ relationship, occurrenceCount }) => {
    const source = indexById.get(relationship.source);
    const target = indexById.get(relationship.target);
    return source === undefined || target === undefined ? [] : [{ source, target, weight: occurrenceCount }];
  });
  const iterations = count > 180 ? 150 : 210;

  for (let iteration = 0; iteration < iterations; iteration += 1) {
    const cooling = 1 - iteration / iterations;
    const forces = nodes.map(() => ({ x: 0, y: 0 }));
    for (let left = 0; left < count; left += 1) {
      for (let right = left + 1; right < count; right += 1) {
        const dx = positions[right].x - positions[left].x || 0.01;
        const dy = positions[right].y - positions[left].y || 0.01;
        const distanceSquared = Math.max(dx * dx + dy * dy, 1800);
        const distance = Math.sqrt(distanceSquared);
        const collision = distance < 158 ? (158 - distance) * 0.11 : 0;
        const repulsion = Math.min(14, 32000 / distanceSquared) + collision;
        const forceX = (dx / distance) * repulsion;
        const forceY = (dy / distance) * repulsion;
        forces[left].x -= forceX;
        forces[left].y -= forceY;
        forces[right].x += forceX;
        forces[right].y += forceY;
      }
    }
    for (const spring of springs) {
      const dx = positions[spring.target].x - positions[spring.source].x;
      const dy = positions[spring.target].y - positions[spring.source].y;
      const distance = Math.max(Math.sqrt(dx * dx + dy * dy), 1);
      const desiredLength = 142 - Math.min(spring.weight, 5) * 3;
      const attraction = (distance - desiredLength) * 0.022;
      const forceX = (dx / distance) * attraction;
      const forceY = (dy / distance) * attraction;
      forces[spring.source].x += forceX;
      forces[spring.source].y += forceY;
      forces[spring.target].x -= forceX;
      forces[spring.target].y -= forceY;
    }
    for (let index = 0; index < count; index += 1) {
      forces[index].x -= positions[index].x * 0.004;
      forces[index].y -= positions[index].y * 0.004;
      velocities[index].x = (velocities[index].x + forces[index].x * cooling) * 0.72;
      velocities[index].y = (velocities[index].y + forces[index].y * cooling) * 0.72;
      positions[index].x += velocities[index].x;
      positions[index].y += velocities[index].y;
    }
  }

  return new Map(nodes.map((node, index) => [
    node.id,
    { x: positions[index].x - 72, y: positions[index].y - 25 },
  ]));
}

function namesForEdge(graph: RelationshipGraphResponse, edge: RelationshipEdge) {
  const names = new Map(graph.nodes.map((node) => [node.id, node.label]));
  return `${names.get(edge.source) ?? edge.source}与${names.get(edge.target) ?? edge.target}`;
}
