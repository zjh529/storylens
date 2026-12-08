import type { ReactNode } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UploadBook } from "@/components/upload-book";

const push = vi.fn();

vi.mock("next/link", () => ({
  default: ({ href, children }: { href: string; children: ReactNode }) => <a href={href}>{children}</a>,
}));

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

  it("offers the existing book and can force a new parse", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            detail: {
              code: "duplicate_book",
              message: "An identical book already exists",
              existing_novel_id: 4,
              existing_title: "已有小说",
              existing_status: "ready",
            },
          }),
          { status: 409, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ novel_id: 8, status: "processing" }), {
          status: 202,
          headers: { "Content-Type": "application/json" },
        }),
      );
    vi.stubGlobal("fetch", fetchMock);
    const { container } = render(<UploadBook />);
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    fireEvent.change(input!, { target: { files: [new File(["Chapter 1"], "story.txt", { type: "text/plain" })] } });
    await userEvent.click(screen.getByRole("button", { name: "开始解析" }));
    expect(await screen.findByRole("link", { name: "打开已有作品" })).toHaveAttribute("href", "/books/4");
    await userEvent.click(screen.getByRole("button", { name: "仍然解析" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/books/8/processing"));
    const forced = fetchMock.mock.calls[1]?.[1] as RequestInit;
    expect(forced.body).toBeInstanceOf(FormData);
    expect((forced.body as FormData).get("force")).toBe("true");
  });
});
