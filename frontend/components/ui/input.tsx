import * as React from "react";
import { cn } from "@/lib/utils";

function Input({ className, type, ...props }: React.ComponentProps<"input">) {
  return (
    <input
      type={type}
      className={cn(
        "h-10 w-full rounded-lg border bg-white/80 px-3 text-sm shadow-sm transition placeholder:text-muted/70 focus-visible:border-primary focus-visible:outline-2 focus-visible:outline-ring/30 disabled:opacity-50",
        className,
      )}
      {...props}
    />
  );
}

export { Input };
