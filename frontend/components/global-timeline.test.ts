import { describe, expect, it } from "vitest";
import { groupEvents } from "@/components/global-timeline";
import type { EventDetail } from "@/lib/types";

function event(id: number, chapterNumber: number): EventDetail {
  return {
    id,
    novel_id: 1,
    title: `Event ${id}`,
    description: "Description",
    importance: 4,
    evidence: "Evidence",
    source_start: 0,
    source_end: 8,
    chapter: { id: chapterNumber, chapter_number: chapterNumber, title: `Chapter ${chapterNumber}` },
    characters: [],
    narrative_scope: "frame",
    narrative_work: null,
  };
}

describe("groupEvents", () => {
  it("groups events and sorts chapters independently of insertion order", () => {
    const groups = groupEvents([event(1, 4), event(2, 1), event(3, 4)]);
    expect(groups.map(([chapter]) => chapter)).toEqual([1, 4]);
    expect(groups[1][1].map((item) => item.id)).toEqual([1, 3]);
  });
});
