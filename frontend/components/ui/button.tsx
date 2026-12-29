import { cva, type VariantProps } from "class-variance-authority";
import { LoaderCircle } from "lucide-react";
import { Slot } from "radix-ui";
import { cn } from "@/lib/format";

export const buttonStyles = cva(
  "relative inline-flex select-none items-center justify-center gap-2 whitespace-nowrap rounded-md font-semibold transition-[background-color,color,border-color,transform,opacity] duration-150 active:scale-[.98] disabled:pointer-events-none disabled:opacity-50 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        primary: "bg-brand text-brand-ink hover:bg-[color-mix(in_oklab,var(--brand),#000_14%)]",
        dark: "bg-navy text-white hover:bg-navy/88 dark:bg-white dark:text-navy",
        outline: "border border-line bg-bg text-ink hover:border-ink/40 hover:bg-surface",
        soft: "bg-tile text-ink hover:brightness-[.97] dark:hover:brightness-125",
        ghost: "text-ink hover:bg-tile",
        danger: "bg-bad-bg text-bad hover:brightness-95",
        ink: "bg-[#0b1220] text-white hover:bg-[#232d3f]",
        light: "bg-white text-navy hover:bg-white/90",
      },
      size: { sm: "h-9 px-3 text-sm", md: "h-11 px-5 text-[length:var(--body)]", lg: "h-12 px-7 text-base", icon: "size-11", "icon-sm": "size-9" },
      block: { true: "w-full" },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

type Props = React.ComponentProps<"button"> & VariantProps<typeof buttonStyles> & { asChild?: boolean; busy?: boolean };

export function Button({ className, variant, size, block, asChild, busy, children, disabled, type, ...rest }: Props) {
  const cls = cn(buttonStyles({ variant, size, block }), className);
  if (asChild) return <Slot.Root className={cls} {...rest}>{children}</Slot.Root>;
  return (
    <button type={type ?? "button"} className={cls} disabled={disabled || busy} aria-busy={busy || undefined} {...rest}>
      {busy && <LoaderCircle className="size-4 animate-spin" aria-hidden />}
      {children}
    </button>
  );
}
