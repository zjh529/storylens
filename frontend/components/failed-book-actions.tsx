"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Play, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { reprocessBook, retryBook } from "@/lib/api";
import { cn } from "@/lib/utils";

type Action = "retry" | "reprocess";

export function resumeLabel(processedChapters: number, totalChapters: number): string {
  if (totalChapters > 0 && processedChapters >= totalChapters) return "继续完成解析";
  return `从第 ${processedChapters + 1} 章继续`;
}

export function FailedBookActions({
  bookId,
  processedChapters,
  totalChapters,
  onStarted,
  showBackToShelf = false,
  align = "center",
}: {
  bookId: number;
  processedChapters: number;
  totalChapters: number;
  onStarted?: () => void;
  showBackToShelf?: boolean;
  align?: "center" | "start";
}) {
  const router = useRouter();
  const [pending, setPending] = useState<Action | null>(null);
  const [error, setError] = useState<string | null>(null);

  const run = async (action: Action) => {
    if (
      action === "reprocess" &&
      !window.confirm("重新解析会清除已提取的人物、事件和关系，并从第一章重新开始。确定继续吗？")
    ) {
      return;
    }
    setPending(action);
    setError(null);
    try {
      if (action === "retry") await retryBook(bookId);
      else await reprocessBook(bookId);
      if (onStarted) onStarted();
      else router.push(`/books/${bookId}/processing`);
    } catch (actionError) {
      setError(actionError instanceof Error ? actionError.message : "操作失败，请稍后重试");
    } finally {
      setPending(null);
    }
  };

  return (
    <div>
      <div
        className={cn(
          "flex flex-wrap items-center gap-3",
          align === "start" ? "justify-start" : "justify-center",
        )}
      >
        <Button disabled={pending !== null} onClick={() => void run("retry")}>
          <Play className="size-4" />
          {pending === "retry" ? "正在继续…" : resumeLabel(processedChapters, totalChapters)}
        </Button>
        <Button variant="outline" disabled={pending !== null} onClick={() => void run("reprocess")}>
          <RotateCcw className="size-4" />
          {pending === "reprocess" ? "正在重新解析…" : "重新解析"}
        </Button>
        {showBackToShelf ? (
          <Button variant="ghost" disabled={pending !== null} onClick={() => router.push("/")}>
            返回书架
          </Button>
        ) : null}
      </div>
      <p className="mt-3 text-xs leading-5 text-muted">
        继续会保留已完成章节的结果；重新解析会清空已有结果，从头开始。
      </p>
      {error ? <p role="alert" className="mt-3 text-xs text-danger">{error}</p> : null}
    </div>
  );
}
