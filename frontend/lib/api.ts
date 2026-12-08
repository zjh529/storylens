import type { BookUploadResponse } from "@/lib/types";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
).replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly detail?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function apiGet<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  return parseResponse<T>(response);
}

export async function uploadBook(
  file: File,
  metadata: { title?: string; author?: string; description?: string; force?: boolean },
): Promise<BookUploadResponse> {
  const body = new FormData();
  body.append("file", file);
  if (metadata.title?.trim()) body.append("title", metadata.title.trim());
  if (metadata.author?.trim()) body.append("author", metadata.author.trim());
  if (metadata.description?.trim()) body.append("description", metadata.description.trim());
  if (metadata.force) body.append("force", "true");

  const response = await fetch(`${API_BASE_URL}/api/books`, {
    method: "POST",
    body,
  });
  return parseResponse<BookUploadResponse>(response);
}

export async function deleteBook(bookId: number): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/books/${bookId}`, {
    method: "DELETE",
  });
  if (!response.ok) await parseResponse<never>(response);
}

export async function retryBook(bookId: number): Promise<BookUploadResponse> {
  const response = await fetch(`${API_BASE_URL}/api/books/${bookId}/retry`, {
    method: "POST",
  });
  return parseResponse<BookUploadResponse>(response);
}

export async function reprocessBook(bookId: number): Promise<BookUploadResponse> {
  const response = await fetch(`${API_BASE_URL}/api/books/${bookId}/reprocess`, {
    method: "POST",
  });
  return parseResponse<BookUploadResponse>(response);
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (response.ok) {
    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  }

  let message = `请求失败（${response.status}）`;
  let detail: unknown;
  try {
    const payload = (await response.json()) as { detail?: unknown };
    detail = payload.detail;
    if (typeof detail === "string" && detail) message = detail;
    else if (detail && typeof detail === "object" && "message" in detail) {
      const nested = (detail as { message?: unknown }).message;
      if (typeof nested === "string" && nested) message = nested;
    }
  } catch {
    // The status code remains useful when an upstream proxy returns non-JSON.
  }
  throw new ApiError(message, response.status, detail);
}
