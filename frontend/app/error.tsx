"use client";

import { Button } from "@/components/ui/button";

export default function GlobalError({ error, reset }: { error: Error; reset: () => void }) {
  return (
    <main className="page-shell flex min-h-[68vh] flex-col items-center justify-center py-16 text-center">
      <p className="eyebrow">中断</p>
      <h1 className="mt-4 font-serif text-3xl font-semibold tracking-tight">页面暂时无法显示</h1>
      <p className="mt-3 max-w-md text-sm leading-7 text-muted">{error.message || "发生了未预期的界面错误。"}</p>
      <Button className="mt-7" onClick={reset}>重新加载</Button>
    </main>
  );
}
