"use client";
import { useId } from "react";
import { cn } from "@/lib/format";

const box = "w-full rounded-md border border-line bg-bg px-3.5 text-ink outline-none transition-[border-color,box-shadow] placeholder:text-muted/80 focus:border-link focus:ring-3 focus:ring-link/20 disabled:bg-surface disabled:text-muted aria-invalid:border-bad";

type Shared = { label: string; hint?: string; error?: string | null; hideLabel?: boolean; wrap?: string };

function Frame({ id, label, hint, error, hideLabel, required, wrap, children }: Shared & { id: string; required?: boolean; children: React.ReactNode }) {
  return (
    <div className={cn("min-w-0", wrap)}>
      <label htmlFor={id} className={cn("mb-1.5 block text-sm font-semibold", hideLabel && "sr-only")}>{label}{!required && !hideLabel ? <span className="font-normal text-muted"> (optional)</span> : null}</label>
      {children}
      {error ? <p id={`${id}-e`} role="alert" className="mt-1.5 text-sm font-medium text-bad">{error}</p> : hint ? <p id={`${id}-h`} className="mt-1.5 text-sm text-muted">{hint}</p> : null}
    </div>
  );
}
const aria = (id: string, s: Shared) => ({ id, "aria-invalid": s.error ? true : undefined, "aria-describedby": s.error ? `${id}-e` : s.hint ? `${id}-h` : undefined });

export function Input({ label, hint, error, hideLabel, wrap, className, id, ...rest }: Shared & React.ComponentProps<"input">) {
  const auto = useId(), key = id ?? auto, s = { label, hint, error, hideLabel, wrap };
  return <Frame {...s} id={key} required={rest.required}><input className={cn(box, "h-11", className)} {...aria(key, s)} {...rest} /></Frame>;
}
export function Textarea({ label, hint, error, hideLabel, wrap, className, id, ...rest }: Shared & React.ComponentProps<"textarea">) {
  const auto = useId(), key = id ?? auto, s = { label, hint, error, hideLabel, wrap };
  return <Frame {...s} id={key} required={rest.required}><textarea rows={4} className={cn(box, "py-2.5", className)} {...aria(key, s)} {...rest} /></Frame>;
}
export function Select({ label, hint, error, hideLabel, wrap, className, id, children, ...rest }: Shared & React.ComponentProps<"select">) {
  const auto = useId(), key = id ?? auto, s = { label, hint, error, hideLabel, wrap };
  return <Frame {...s} id={key} required={rest.required}><select className={cn(box, "h-11 pr-8", className)} {...aria(key, s)} {...rest}>{children}</select></Frame>;
}
export function Check({ label, hint, className, ...rest }: { label: React.ReactNode; hint?: string } & Omit<React.ComponentProps<"input">, "type">) {
  return (
    <label className={cn("flex cursor-pointer items-start gap-3 py-1", className)}>
      <input type="checkbox" className="mt-0.5 size-5 shrink-0 accent-[var(--brand)]" {...rest} />
      <span className="min-w-0"><span className="block">{label}</span>{hint && <span className="block text-sm text-muted">{hint}</span>}</span>
    </label>
  );
}
