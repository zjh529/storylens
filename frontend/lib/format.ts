import type { NovelStatus, RelationshipType } from "@/lib/types";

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

export function progressPercent(processed: number, total: number): number {
  if (total <= 0) return 0;
  return Math.min(100, Math.round((processed / total) * 100));
}
