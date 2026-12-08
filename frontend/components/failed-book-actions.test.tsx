import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FailedBookActions, resumeLabel } from "@/components/failed-book-actions";

const push = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
}));

function jsonResponse(body: unknown, status = 202) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("FailedBookActions", () => {
  beforeEach(() => {
    push.mockReset();
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("labels the resume button with the next unfinished chapter", () => {
    expect(resumeLabel(3, 10)).toBe("从第 4 章继续");
    expect(resumeLabel(0, 0)).toBe("从第 1 章继续");
    expect(resumeLabel(10, 10)).toBe("继续完成解析");
  });

  it("calls /retry and notifies the parent", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ novel_id: 5, status: "processing" }));
    vi.stubGlobal("fetch", fetchMock);
    const onStarted = vi.fn();
    render(<FailedBookActions bookId={5} processedChapters={2} totalChapters={6} onStarted={onStarted} />);

    await userEvent.click(screen.getByRole("button", { name: /从第 3 章继续/ }));

    await waitFor(() => expect(onStarted).toHaveBeenCalledTimes(1));
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/books\/5\/retry$/),
      expect.objectContaining({ method: "POST" }),
    );
    expect(push).not.toHaveBeenCalled();
  });

  it("calls /reprocess after confirmation and opens the processing page", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ novel_id: 5, status: "processing" }));
    vi.stubGlobal("fetch", fetchMock);
    vi.spyOn(window, "confirm").mockReturnValue(true);
    render(<FailedBookActions bookId={5} processedChapters={2} totalChapters={6} />);

    await userEvent.click(screen.getByRole("button", { name: /重新解析/ }));

    await waitFor(() => expect(push).toHaveBeenCalledWith("/books/5/processing"));
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/books\/5\/reprocess$/),
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("does nothing when reprocess confirmation is cancelled", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    vi.spyOn(window, "confirm").mockReturnValue(false);
    render(<FailedBookActions bookId={5} processedChapters={2} totalChapters={6} />);

    await userEvent.click(screen.getByRole("button", { name: /重新解析/ }));

    expect(fetchMock).not.toHaveBeenCalled();
    expect(push).not.toHaveBeenCalled();
  });

  it("shows the backend error when retry is rejected", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ detail: "Only a failed book can be retried" }, 409)),
    );
    render(<FailedBookActions bookId={5} processedChapters={2} totalChapters={6} />);

    await userEvent.click(screen.getByRole("button", { name: /从第 3 章继续/ }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Only a failed book can be retried");
  });
});
