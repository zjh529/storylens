"use client";

import { useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { FileText, LoaderCircle, UploadCloud, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { uploadBook } from "@/lib/api";
import { cn } from "@/lib/utils";

const MAX_UPLOAD_BYTES = 25 * 1024 * 1024;

export function UploadBook() {
  const router = useRouter();
  const fileInput = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [title, setTitle] = useState("");
  const [author, setAuthor] = useState("");
  const [error, setError] = useState<string | null>(null);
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
    if (!title) setTitle(candidate.name.replace(/\.(txt|epub)$/i, ""));
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!file) {
      setError("请先选择一本小说");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const result = await uploadBook(file, { title, author });
      router.push(`/books/${result.novel_id}/processing`);
    } catch (uploadError) {
      setError(uploadError instanceof Error ? uploadError.message : "上传失败，请重试");
      setSubmitting(false);
    }
  };

  return (
    <Card id="upload" className="overflow-hidden bg-paper-strong shadow-[0_18px_50px_rgb(38_48_42/10%)]">
      <div className="border-b px-6 py-5">
        <p className="eyebrow">Start a decomposition</p>
        <h2 className="mt-2 font-serif text-2xl font-semibold">上传一本小说</h2>
        <p className="mt-2 text-sm leading-6 text-muted">支持 TXT / EPUB，单文件不超过 25 MB。</p>
      </div>
      <form className="space-y-4 p-6" onSubmit={submit}>
        <input ref={fileInput} className="sr-only" type="file" accept=".txt,.epub" onChange={(event) => chooseFile(event.target.files?.[0])} />
        <button
          type="button"
          className={cn(
            "group grid min-h-36 w-full place-items-center rounded-xl border border-dashed px-4 text-center transition",
            dragging ? "border-primary bg-primary/5" : "bg-background/45 hover:border-primary/60 hover:bg-primary/[0.025]",
          )}
          onClick={() => fileInput.current?.click()}
          onDragEnter={(event) => { event.preventDefault(); setDragging(true); }}
          onDragOver={(event) => event.preventDefault()}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => { event.preventDefault(); setDragging(false); chooseFile(event.dataTransfer.files[0]); }}
        >
          {file ? (
            <span className="flex items-center gap-3 text-left">
              <span className="grid size-11 place-items-center rounded-lg bg-primary/10 text-primary"><FileText className="size-5" /></span>
              <span>
                <span className="block max-w-60 truncate text-sm font-semibold">{file.name}</span>
                <span className="mt-1 block text-xs text-muted">{(file.size / 1024 / 1024).toFixed(2)} MB</span>
              </span>
              <X className="size-4 text-muted hover:text-danger" onClick={(event) => { event.stopPropagation(); setFile(null); }} />
            </span>
          ) : (
            <span>
              <UploadCloud className="mx-auto size-7 text-primary transition-transform group-hover:-translate-y-0.5" />
              <span className="mt-3 block text-sm font-semibold">拖入文件，或点击选择</span>
              <span className="mt-1 block text-xs text-muted">.txt · .epub</span>
            </span>
          )}
        </button>

        <div className="grid gap-3 sm:grid-cols-2">
          <label className="space-y-1.5 text-xs font-semibold text-muted">书名（可选）<Input value={title} onChange={(event) => setTitle(event.target.value)} maxLength={300} /></label>
          <label className="space-y-1.5 text-xs font-semibold text-muted">作者（可选）<Input value={author} onChange={(event) => setAuthor(event.target.value)} maxLength={300} /></label>
        </div>

        {error ? <p role="alert" className="text-sm font-medium text-danger">{error}</p> : null}
        <Button className="w-full" size="lg" type="submit" disabled={submitting}>
          {submitting ? <LoaderCircle className="size-4 animate-spin" /> : <UploadCloud className="size-4" />}
          {submitting ? "正在上传…" : "开始解析"}
        </Button>
      </form>
    </Card>
  );
}
