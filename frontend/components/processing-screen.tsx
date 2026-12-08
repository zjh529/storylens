"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { AlertTriangle, CircleCheck, LoaderCircle } from "lucide-react";
import { FailedBookActions } from "@/components/failed-book-actions";
import { ErrorState } from "@/components/query-state";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useApiQuery } from "@/hooks/use-api-query";
import { formatTokenUsage, progressPercent } from "@/lib/format";
import type { BookStatusResponse } from "@/lib/types";

export function ProcessingScreen({ bookId }: { bookId: number }) {
  const router = useRouter();
  const status = useApiQuery<BookStatusResponse>(`/api/books/${bookId}/status`, 2000);
  const percent = status.data ? progressPercent(status.data.processed_chapters, status.data.total_chapters) : 0;

  useEffect(() => {
    if (status.data?.status !== "ready") return;
    const timeout = window.setTimeout(() => router.replace(`/books/${bookId}`), 900);
    return () => window.clearTimeout(timeout);
  }, [bookId, router, status.data?.status]);

  return (
    <main className="page-shell py-14 lg:py-20">
      <div className="mx-auto max-w-xl">
        {status.error ? <ErrorState error={status.error} retry={status.refetch} /> : null}
        {!status.error ? (
          <Card className="bg-paper-strong px-7 py-10 text-center sm:px-12 sm:py-14">
            {status.data?.status === "failed" ? (
              <div>
                <AlertTriangle className="mx-auto size-6 text-danger" strokeWidth={1.5} />
                <p className="eyebrow mt-6">中断</p>
                <h2 className="mt-3 font-serif text-3xl font-semibold tracking-tight">作品解析未完成</h2>
                <p className="mx-auto mt-4 max-w-md text-sm leading-7 text-muted">{status.data.error_message || "后台处理发生未知错误。"}</p>
                {status.data.total_chapters > 0 ? (
                  <p className="mt-2 font-serif text-sm text-muted">
                    已完成 {status.data.processed_chapters} / {status.data.total_chapters} 章
                  </p>
                ) : null}
                <div className="mt-7">
                  <FailedBookActions
                    bookId={bookId}
                    processedChapters={status.data.processed_chapters}
                    totalChapters={status.data.total_chapters}
                    onStarted={status.refetch}
                    showBackToShelf
                  />
                </div>
              </div>
            ) : status.data?.status === "ready" ? (
              <div>
                <CircleCheck className="mx-auto size-6 text-accent" strokeWidth={1.5} />
                <p className="eyebrow mt-6">完成</p>
                <h2 className="mt-3 font-serif text-3xl font-semibold tracking-tight">作品档案已准备好</h2>
                <p className="mt-3 text-sm text-muted">正在进入作品总览…</p>
              </div>
            ) : (
              <div>
                <p className="eyebrow">整理中</p>
                <h2 className="mt-3 font-serif text-3xl font-semibold tracking-tight">正在解析作品</h2>
                <p className="folio mt-8 text-6xl text-accent">{percent}<span className="text-3xl">%</span></p>
                <p className="mt-3 font-serif text-sm text-muted">
                  {status.data?.total_chapters
                    ? `第 ${status.data.processed_chapters} 章 · 共 ${status.data.total_chapters} 章`
                    : "正在识别文本编码与章节边界"}
                </p>
                <Progress className="mt-6" value={percent} />
                <p className="mt-5 text-sm leading-7 text-muted">
                  {status.loading && !status.data ? <LoaderCircle className="mr-2 inline size-3.5 animate-spin" /> : null}
                  {status.data?.total_chapters
                    ? "逐章提取人物、事件、关系与证据。此页可以留着，完成后会自动进入总览。"
                    : "识别出章节后，会开始提取人物、事件、关系与证据。"}
                </p>
                {status.data?.llm_usage ? (
                  <p className="mt-3 text-xs leading-5 text-muted">{formatTokenUsage(status.data.llm_usage)}</p>
                ) : null}
                {status.data?.processing_warnings.length ? (
                  <div className="note mt-6 px-4 py-3 text-left text-xs leading-6">
                    {status.data.processing_warnings.join("；")}
                  </div>
                ) : null}
              </div>
            )}
          </Card>
        ) : null}
      </div>
    </main>
  );
}
