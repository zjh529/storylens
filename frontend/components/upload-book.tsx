"use client";

import { useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiError, uploadBook } from "@/lib/api";
import type { NovelStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

const MAX_UPLOAD_BYTES = 25 * 1024 * 1024;

interface ExistingBook {
  novelId: number;
  title: string;
  status: NovelStatus;
}

function existingBookHref(book: ExistingBook): string {
  return book.status === "processing" ? `/books/${book.novelId}/processing` : `/books/${book.novelId}`;
}

function readExistingBook(error: unknown): ExistingBook | null {
  if (!(error instanceof ApiError) || error.status !== 409 || !error.detail || typeof error.detail !== "object") {
    return null;
  }
  const detail = error.detail as {
    code?: unknown;
    existing_novel_id?: unknown;
    existing_title?: unknown;
    existing_status?: unknown;
  };
  if (detail.code !== "duplicate_book" || typeof detail.existing_novel_id !== "number") return null;
  const status = detail.existing_status;
  return {
    novelId: detail.existing_novel_id,
    title: typeof detail.existing_title === "string" ? detail.existing_title : "已有作品",
    status: status === "ready" || status === "failed" || status === "processing" ? status : "ready",
  };
}

export function UploadBook() {
  const router = useRouter();
  const fileInput = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [title, setTitle] = useState("");
  const [author, setAuthor] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [existing, setExisting] = useState<ExistingBook | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const chooseFile = (candidate?: File) => {
    if (!candidate) return;
    const suffix = candidate.name.split(".").pop()?.toLowerCase();
    if (suffix !== "txt" && suffix !== "epub") {
      setError("仅支持 .txt 与 .epub 文件");
      return;
    }
    if (candidate.size === 0 || candidate.size > MAX_UPLOAD_BYTES) {
      setError("文件必须大于 0 且不超过 25 MB");
      return;
    }
    setFile(candidate);
    setError(null);
    setExisting(null);
    if (!title) setTitle(candidate.name.replace(/\.(txt|epub)$/i, ""));
  };

  const send = async (force = false) => {
    if (!file) {
      setError("请先选择一本小说");
      return;
    }
    setSubmitting(true);
    setError(null);
    if (force) setExisting(null);
    try {
      const result = await uploadBook(file, { title, author, force });
      router.push(`/books/${result.novel_id}/processing`);
    } catch (uploadError) {
      const duplicate = readExistingBook(uploadError);
      if (duplicate) setExisting(duplicate);
      else setError(uploadError instanceof Error ? uploadError.message : "上传失败，请重试");
      setSubmitting(false);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void send(false);
  };

  return (
    <section id="upload" className="border-y bg-paper/40">
      <form className="page-shell grid gap-8 py-12 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] lg:items-end lg:py-14" onSubmit={submit}>
        <div>
          <p className="eyebrow">著录</p>
          <h2 className="mt-3 font-serif text-3xl font-semibold tracking-tight">把一本书放上书架</h2>
          <p className="mt-3 max-w-md text-sm leading-7 text-muted">TXT 或 EPUB，单份不超过 25 MB。书名和作者可以空着，之后仍能改口。</p>
        </div>
        <div className="space-y-5">
          <input ref={fileInput} className="sr-only" type="file" accept=".txt,.epub" onChange={(event) => chooseFile(event.target.files?.[0])} />
          <button
            type="button"
            className={cn(
              "flex min-h-24 w-full items-end justify-between gap-4 border-b pb-3 text-left transition",
              dragging ? "border-accent" : "border-rule hover:border-accent",
            )}
            onClick={() => fileInput.current?.click()}
            onDragEnter={(event) => { event.preventDefault(); setDragging(true); }}
            onDragOver={(event) => event.preventDefault()}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => { event.preventDefault(); setDragging(false); chooseFile(event.dataTransfer.files[0]); }}
          >
            {file ? (
              <>
                <span>
                  <span className="block font-serif text-xl">{file.name}</span>
                  <span className="mt-1 block text-xs text-muted">{(file.size / 1024 / 1024).toFixed(2)} MB</span>
                </span>
                <X className="mb-1 size-4 text-muted hover:text-danger" onClick={(event) => { event.stopPropagation(); setFile(null); }} />
              </>
            ) : (
              <span>
                <span className="block font-serif text-xl text-foreground/80">将书稿放在这条线上</span>
                <span className="mt-1 block text-xs tracking-wide text-muted">或点此取来 · .txt · .epub</span>
              </span>
            )}
          </button>
          <div className="grid gap-5 sm:grid-cols-2">
            <label className="text-xs tracking-[0.14em] text-muted">书名（可选）<Input value={title} onChange={(event) => setTitle(event.target.value)} maxLength={300} className="slip-input" /></label>
            <label className="text-xs tracking-[0.14em] text-muted">作者（可选）<Input value={author} onChange={(event) => setAuthor(event.target.value)} maxLength={300} className="slip-input" /></label>
          </div>
          {existing ? (
            <div role="status" className="border-l border-accent px-4 py-1 text-sm">
              <p>这本书已经在架上：{existing.title}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button asChild variant="outline" size="sm">
                  <Link href={existingBookHref(existing)}>打开已有作品</Link>
                </Button>
                <Button type="button" size="sm" disabled={submitting} onClick={() => void send(true)}>
                  仍然解析
                </Button>
              </div>
            </div>
          ) : null}
          {error ? <p role="alert" className="text-sm text-danger">{error}</p> : null}
          <Button size="lg" type="submit" disabled={submitting}>
            {submitting ? "正在放上书架…" : "开始解析"}
          </Button>
        </div>
      </form>
    </section>
  );
}
