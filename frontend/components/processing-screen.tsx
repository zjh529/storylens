"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { AlertTriangle, BookOpenCheck, CircleCheck, LoaderCircle } from "lucide-react";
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
    <main className="page-shell py-12 lg:py-20">
      <div className="mx-auto max-w-2xl">
        {status.error ? <ErrorState error={status.error} retry={status.refetch} /> : null}
        {!status.error ? (
          <Card className="overflow-hidden p-7 sm:p-10">
            {status.data?.status === "failed" ? (
              <div className="text-center">
                <span className="mx-auto grid size-14 place-items-center rounded-full bg-red-100 text-danger"><AlertTriangle /></span>
                <p className="eyebrow mt-5">Processing failed</p>
                <h2 className="mt-2 font-serif text-3xl font-semibold">作品解析未完成</h2>
                <p className="mx-auto mt-4 max-w-lg text-sm leading-7 text-muted">{status.data.error_message || "后台处理发生未知错误。"}</p>
                {status.data.total_chapters > 0 ? (
                  <p className="mt-2 text-xs text-muted">
                    已完成 {status.data.processed_chapters} / {status.data.total_chapters} 章
                  </p>
                ) : null}
                <div className="mt-6">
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
              <div className="text-center">
                <span className="mx-auto grid size-14 place-items-center rounded-full bg-primary/10 text-primary"><CircleCheck /></span>
                <p className="eyebrow mt-5">Decomposition complete</p>
                <h2 className="mt-2 font-serif text-3xl font-semibold">作品档案已准备好</h2>
                <p className="mt-3 text-sm text-muted">正在进入作品总览…</p>
              </div>
            ) : (
              <>
                <div className="flex items-start gap-4">
                  <span className="grid size-12 shrink-0 place-items-center rounded-xl bg-accent-soft text-accent">
                    {status.loading ? <LoaderCircle className="animate-spin" /> : <BookOpenCheck />}
                  </span>
                  <div>
                    <p className="eyebrow">Building the story map</p>
                    <h2 className="mt-2 font-serif text-2xl font-semibold">正在解析作品</h2>
                    <p className="mt-2 text-sm leading-6 text-muted">
                      {status.data?.total_chapters ? "逐章提取人物、事件、关系与证据。" : "正在识别文本编码与章节边界。"}
                    </p>
                  </div>
                </div>
                <div className="mt-8">
                  <div className="mb-3 flex items-end justify-between">
                    <span className="text-sm font-semibold">
                      {status.data?.processed_chapters ?? 0} / {status.data?.total_chapters || "—"} 章
                    </span>
                    <span className="font-serif text-2xl font-semibold text-primary">{percent}%</span>
                  </div>
                  <Progress value={percent} />
                  <p className="mt-4 text-xs leading-5 text-muted">长篇作品需要一些时间。你可以保留此页面，完成后会自动跳转。</p>
                  {status.data?.llm_usage ? (
                    <p className="mt-2 text-xs leading-5 text-muted">{formatTokenUsage(status.data.llm_usage)}</p>
                  ) : null}
                </div>
                {status.data?.processing_warnings.length ? (
                  <div className="mt-6 rounded-lg bg-amber-50 p-4 text-xs leading-6 text-amber-900">
                    {status.data.processing_warnings.join("；")}
                  </div>
                ) : null}
              </>
            )}
          </Card>
        ) : null}
      </div>
    </main>
  );
}
