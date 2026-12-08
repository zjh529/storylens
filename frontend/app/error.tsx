"use client";

import { AlertTriangle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

export default function GlobalError({ error, reset }: { error: Error; reset: () => void }) {
  return (
    <main className="page-shell py-16">
      <Card className="mx-auto max-w-xl p-8 text-center">
        <AlertTriangle className="mx-auto size-8 text-danger" />
        <h1 className="mt-4 font-serif text-2xl font-semibold">页面暂时无法显示</h1>
        <p className="mt-3 text-sm leading-6 text-muted">{error.message || "发生了未预期的界面错误。"}</p>
        <Button className="mt-6" onClick={reset}>重新加载</Button>
      </Card>
    </main>
  );
}
