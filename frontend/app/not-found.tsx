import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <main className="page-shell flex min-h-[68vh] flex-col items-center justify-center py-16 text-center">
      <p className="folio text-7xl text-accent/35">404</p>
      <h1 className="mt-4 font-serif text-3xl font-semibold tracking-tight">没有找到这页内容</h1>
      <p className="mt-3 max-w-md text-sm leading-7 text-muted">作品可能已被删除，或者链接地址不完整。</p>
      <Button asChild className="mt-7"><Link href="/">返回书架</Link></Button>
    </main>
  );
}
