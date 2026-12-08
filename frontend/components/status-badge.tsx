import { Badge } from "@/components/ui/badge";
import { statusLabels } from "@/lib/format";
import type { NovelStatus } from "@/lib/types";

export function StatusBadge({ status }: { status: NovelStatus }) {
  return (
    <Badge variant={status === "failed" ? "danger" : status === "processing" ? "accent" : "default"}>
      <span
        className={`mr-1.5 size-1.5 rounded-full ${
          status === "failed"
            ? "bg-danger"
            : status === "processing"
              ? "animate-pulse bg-accent"
              : "bg-primary"
        }`}
      />
      {statusLabels[status]}
    </Badge>
  );
}
