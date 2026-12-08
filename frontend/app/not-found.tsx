import Link from "next/link";
import { BookX } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

export default function NotFound() {
  return (
    <main className="page-shell py-16">
      <Card className="mx-auto max-w-lg p-8 text-center">
        <BookX className="mx-auto size-8 text-muted" />
        <h1 className="mt-4 font-serif text-2xl font-semibold">没有找到这页内容</h1>
        <p className="mt-3 text-sm text-muted">作品可能已被删除，或者链接地址不完整。</p>
        <Button asChild className="mt-6"><Link href="/">返回书架</Link></Button>
      </Card>
    </main>
  );
}
