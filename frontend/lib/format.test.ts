import { describe, expect, it } from "vitest";
import { progressPercent, relationshipLabels, statusLabels } from "@/lib/format";

describe("format helpers", () => {
  it("calculates bounded processing progress", () => {
    expect(progressPercent(18, 42)).toBe(43);
    expect(progressPercent(1, 0)).toBe(0);
    expect(progressPercent(8, 4)).toBe(100);
  });

  it("provides complete status and relationship labels", () => {
    expect(statusLabels.failed).toBe("处理失败");
    expect(relationshipLabels.romantic).toBe("恋爱");
    expect(Object.keys(relationshipLabels)).toHaveLength(6);
  });
});
