import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center border px-2 py-1 text-[11px] font-medium leading-none tracking-wide",
  {
    variants: {
      variant: {
        default: "border-foreground/15 bg-transparent text-foreground",
        accent: "border-accent/25 bg-accent-soft text-accent",
        outline: "bg-transparent text-muted",
        danger: "border-danger/25 bg-danger-soft text-danger",
      },
    },
    defaultVariants: { variant: "default" },
  },
);

function Badge({
  className,
  variant,
  ...props
}: React.ComponentProps<"span"> & VariantProps<typeof badgeVariants>) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge, badgeVariants };
