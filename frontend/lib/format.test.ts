import { describe, expect, it } from "vitest";
import { chapterEvidenceHref, formatTokenUsage, progressPercent, relationshipLabels, statusLabels } from "@/lib/format";

describe("format helpers", () => {
  it("calculates bounded processing progress", () => {
    expect(progressPercent(18, 42)).toBe(43);
    expect(progressPercent(1, 0)).toBe(0);
    expect(progressPercent(8, 4)).toBe(100);
  });

  it("formats model usage and evidence chapter links", () => {
    expect(formatTokenUsage({ input_tokens: 0, output_tokens: 0, total_tokens: 0, call_count: 0 })).toBe(
      "尚未记录模型用量",
    );
    expect(
      formatTokenUsage({ input_tokens: 1200, output_tokens: 30, total_tokens: 1230, call_count: 4 }),
    ).toContain("1,200");
    expect(formatTokenUsage({ input_tokens: 1200, output_tokens: 30, total_tokens: 1230, call_count: 4 })).toContain(
      "4 次调用",
    );
    expect(chapterEvidenceHref(3, 9, { source_start: 12, source_end: 40 })).toBe(
      "/books/3/chapters/9?start=12&end=40",
    );
    expect(chapterEvidenceHref(3, 9, { source_start: null, source_end: null })).toBe("/books/3/chapters/9");
  });

  it("provides complete status and relationship labels", () => {
    expect(statusLabels.failed).toBe("处理失败");
    expect(relationshipLabels.romantic).toBe("恋爱");
    expect(Object.keys(relationshipLabels)).toHaveLength(6);
  });
});
