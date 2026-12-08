import type { ReactNode } from "react";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChapterReader } from "@/components/chapter-reader";

vi.mock("next/link", () => ({
  default: ({ href, children }: { href: string; children: ReactNode }) => <a href={href}>{children}</a>,
}));

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams("start=6&end=14"),
}));

vi.mock("@/hooks/use-api-query", () => ({
  useApiQuery: (path: string) => {
    if (path.startsWith("/api/chapters/")) {
      return {
        loading: false,
        error: null,
        refetch: vi.fn(),
        data: {
          id: 4,
          novel_id: 1,
          chapter_number: 1,
          title: "Opening",
          summary: "A short chapter.",
          event_count: 0,
          narrative_segments: [],
          raw_text: "Hello evidence",
          llm_usage: { input_tokens: 0, output_tokens: 0, total_tokens: 0, call_count: 0 },
        },
      };
    }
    return { loading: false, error: null, refetch: vi.fn(), data: { items: [], total: 0 } };
  },
}));

describe("ChapterReader evidence scroll", () => {
  afterEach(() => {
    cleanup();
  });

  it("scrolls the evidence highlight into view", () => {
    const scrollIntoView = vi.fn();
    Element.prototype.scrollIntoView = scrollIntoView;
    render(<ChapterReader bookId={1} chapterId={4} />);
    expect(screen.getByText("evidence").tagName).toBe("MARK");
    expect(scrollIntoView).toHaveBeenCalled();
  });
});
