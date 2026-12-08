import { AlertTriangle, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export function LoadingGrid({ count = 3 }: { count?: number }) {
  return (
    <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3" aria-label="正在加载">
      {Array.from({ length: count }, (_, index) => (
        <Card key={index} className="space-y-4 p-5">
          <Skeleton className="h-8 w-16" />
          <Skeleton className="h-5 w-2/3" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-4/5" />
        </Card>
      ))}
    </div>
  );
}

export function ErrorState({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <Card className="border-danger/25 bg-danger-soft p-8 text-center">
      <AlertTriangle className="mx-auto mb-3 size-6 text-danger" strokeWidth={1.5} />
      <h2 className="font-serif text-xl font-semibold">暂时无法读取数据</h2>
      <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-muted">{error.message}</p>
      {retry ? (
        <Button className="mt-5" variant="outline" size="sm" onClick={retry}>
          <RotateCcw className="size-4" /> 重新加载
        </Button>
      ) : null}
    </Card>
  );
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <Card className="border-dashed bg-transparent p-10 text-center">
      <p className="font-display text-2xl text-accent/70" aria-hidden="true">§</p>
      <h2 className="mt-3 font-serif text-xl font-semibold">{title}</h2>
      <p className="mx-auto mt-2 max-w-lg text-sm leading-7 text-muted">{description}</p>
    </Card>
  );
}
