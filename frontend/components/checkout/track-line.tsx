"use client";
import { Check, type LucideIcon } from "lucide-react";
import { m } from "@/components/ui/motion";
import { cn } from "@/lib/format";

/** Steps on a line that fills as you move along it. */
export function TrackLine({ steps, icons, at, bad, done }: { steps: string[]; icons?: LucideIcon[]; at: number; bad?: boolean; done?: boolean }) {
  const last = steps.length - 1, share = last > 0 ? Math.max(0, Math.min(at, last)) / last : 0;
  return (
    <div className="relative">
      <div aria-hidden className="absolute top-[19px] h-0.5 bg-line" style={{ left: `${50 / steps.length}%`, right: `${50 / steps.length}%` }}><m.span initial={{ scaleX: 0 }} animate={{ scaleX: share }} transition={{ duration: 0.9, ease: [0.2, 0.9, 0.25, 1] }} className={cn("block h-full origin-left", bad ? "bg-bad" : "bg-brand dark:bg-link")} /></div>
      <ol className="relative flex">{steps.map((s, i) => {
        const past = i < at || (done && i === at), here = i === at && !past, Icon = icons?.[i];
        return (
          <li key={s} aria-current={i === at ? "step" : undefined} className="flex flex-1 flex-col items-center gap-2 text-center">
            <span aria-hidden className={cn("num relative grid size-10 place-items-center rounded-full border-2 text-sm font-semibold transition-colors duration-500", past ? "border-brand bg-brand text-white" : here ? (bad ? "border-bad bg-bg text-bad" : "border-brand bg-bg text-brand dark:border-link dark:text-link") : "border-line bg-bg text-muted")}>
              {here && !bad && <span className="absolute -inset-1.5 rounded-full border-2 border-brand/25" />}{past && !Icon ? <Check className="size-4.5 animate-pop" strokeWidth={2.6} /> : Icon ? <Icon className="size-4.5" /> : i + 1}
            </span>
            <span className={cn("px-1 text-[13px] leading-tight sm:text-sm", i === at ? "font-semibold" : i < at ? "font-medium" : "text-muted")}>{s}{i < at && <span className="sr-only"> (done)</span>}</span>
          </li>
        );
      })}</ol>
    </div>
  );
}
