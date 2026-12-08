import { cn } from "@/lib/utils";

export function Importance({ value, compact = false }: { value: number; compact?: boolean }) {
  return (
    <span className="inline-flex items-center gap-1" aria-label={`重要度 ${value}/5`}>
      {Array.from({ length: 5 }, (_, index) => (
        <span
          key={index}
          className={cn(
            "rounded-full",
            compact ? "size-1.5" : "size-2",
            index < value ? "bg-accent" : "bg-border",
          )}
        />
      ))}
    </span>
  );
}
