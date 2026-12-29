import { Check } from "lucide-react";
import { Mark } from "@/components/art";
import { cn } from "@/lib/format";

/** Steps drawn as the line a robot follows. The robot stands at the current step. */
export function TrackLine({ steps, at, bad }: { steps: string[]; at: number; bad?: boolean }) {
  const share = steps.length > 1 ? (Math.max(0, Math.min(at, steps.length - 1)) / (steps.length - 1)) * 100 : 0;
  return (
    <div className="px-4 pt-9">
      <div className="track mx-[calc(50%/var(--n))]" style={{ "--n": steps.length } as React.CSSProperties}>
        <i style={{ width: `${share}%`, background: bad ? "var(--bad)" : undefined }} />
        <span aria-hidden className="absolute -top-[34px] transition-[left] duration-1000 ease-snap" style={{ left: `calc(${share}% - 16px)` }}><Mark /></span>
        {steps.map((s, i) => <span key={s} aria-hidden className={cn("absolute top-1/2 grid size-4 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full border-[3px] bg-bg transition-colors duration-500", i <= at ? (bad ? "border-bad" : "border-brand") : "border-line", i < at && !bad && "bg-brand")} style={{ left: `${(i / (steps.length - 1)) * 100}%` }}>{i < at && !bad && <Check className="size-2.5 text-white" strokeWidth={5} />}</span>)}
      </div>
      <ol className="mt-3.5 flex">{steps.map((s, i) => <li key={s} aria-current={i === at ? "step" : undefined} className={cn("flex-1 text-center text-[13px] leading-tight sm:text-sm", i === at ? "font-bold" : i < at ? "font-medium" : "text-muted")}>{s}{i < at && <span className="sr-only"> (done)</span>}</li>)}</ol>
    </div>
  );
}
