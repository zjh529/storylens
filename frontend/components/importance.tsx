import { cn } from "@/lib/utils";

export function Importance({ value, compact = false }: { value: number; compact?: boolean }) {
  return (
    <span className="inline-flex items-end gap-0.5" aria-label={`重要度 ${value}/5`}>
      {Array.from({ length: 5 }, (_, index) => (
        <span
          key={index}
          className={cn(
            "inline-block w-[3px]",
            compact ? "h-2" : "h-2.5",
            index < value ? "bg-accent" : "bg-rule",
          )}
        />
      ))}
    </span>
  );
}
