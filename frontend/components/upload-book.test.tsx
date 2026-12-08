import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UploadBook } from "@/components/upload-book";

const push = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
}));

describe("UploadBook", () => {
  beforeEach(() => {
    push.mockReset();
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("rejects unsupported file types before a request is made", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const { container } = render(<UploadBook />);
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    expect(input).not.toBeNull();
    fireEvent.change(input!, {
      target: { files: [new File(["pdf"], "story.pdf", { type: "application/pdf" })] },
    });
    expect(screen.getByRole("alert")).toHaveTextContent("仅支持 .txt 与 .epub 文件");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("uploads a valid TXT and navigates to processing", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ novel_id: 7, status: "processing" }), {
          status: 202,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    const { container } = render(<UploadBook />);
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    fireEvent.change(input!, { target: { files: [new File(["Chapter 1"], "story.txt", { type: "text/plain" })] } });
    await userEvent.click(screen.getByRole("button", { name: "开始解析" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/books/7/processing"));
  });
});
