import type { LLMUsageStats, NovelStatus, RelationshipType } from "@/lib/types";

export const statusLabels: Record<NovelStatus, string> = {
  processing: "解析中",
  ready: "可阅读",
  failed: "处理失败",
};

export const relationshipLabels: Record<RelationshipType, string> = {
  family: "亲属",
  romantic: "恋爱",
  friend: "朋友",
  enemy: "敌对",
  colleague: "同僚",
  other: "其他",
};

export function formatDate(value: string): string {
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "short",
    day: "numeric",
  }).format(new Date(value));
}

export function formatTokenUsage(usage: LLMUsageStats): string {
  if (usage.call_count <= 0 && usage.total_tokens <= 0) return "尚未记录模型用量";
  const number = new Intl.NumberFormat("zh-CN");
  return `输入 ${number.format(usage.input_tokens)} · 输出 ${number.format(usage.output_tokens)} · 合计 ${number.format(usage.total_tokens)} tokens · ${number.format(usage.call_count)} 次调用`;
}

export function chapterEvidenceHref(
  bookId: number,
  chapterId: number,
  position?: { source_start?: number | null; source_end?: number | null },
): string {
  const params = new URLSearchParams();
  if (position?.source_start != null && position.source_start >= 0) {
    params.set("start", String(position.source_start));
  }
  if (position?.source_end != null && position.source_end >= 0) {
    params.set("end", String(position.source_end));
  }
  const query = params.toString();
  const path = `/books/${bookId}/chapters/${chapterId}`;
  return query ? `${path}?${query}` : path;
}

export function progressPercent(processed: number, total: number): number {
  if (total <= 0) return 0;
  return Math.min(100, Math.round((processed / total) * 100));
}
