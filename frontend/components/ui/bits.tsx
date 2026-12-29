import { CircleAlert, CircleCheck, Info } from "lucide-react";
import Link from "next/link";
import { cn } from "@/lib/format";

const tones = { neutral: "bg-tile text-ink", ok: "bg-ok-bg text-ok", warn: "bg-warn-bg text-warn", bad: "bg-bad-bg text-bad", brand: "bg-brand text-brand-ink" };
export type Tone = keyof typeof tones;

export const Badge = ({ tone = "neutral", className, ...p }: React.ComponentProps<"span"> & { tone?: Tone }) => (
  <span className={cn("inline-flex items-center gap-1 whitespace-nowrap rounded-sm px-2 py-0.5 text-[13px] font-semibold", tones[tone], className)} {...p} />
);
export const Skeleton = ({ className }: { className?: string }) => <div aria-hidden className={cn("skeleton", className)} />;

export function Notice({ tone = "neutral", children, className }: { tone?: "neutral" | "ok" | "warn" | "bad"; children: React.ReactNode; className?: string }) {
  const Icon = tone === "ok" ? CircleCheck : tone === "neutral" ? Info : CircleAlert;
  return <div role={tone === "bad" ? "alert" : "status"} className={cn("flex items-start gap-3 rounded-md px-4 py-3 text-[length:var(--body)]", tones[tone], className)}><Icon className="mt-0.5 size-5 shrink-0" aria-hidden /><div className="min-w-0">{children}</div></div>;
}
export function Empty({ title, children, action, art, as: Tag = "h2" }: { as?: "h1" | "h2"; title: string; children?: React.ReactNode; action?: React.ReactNode; art?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center px-4 py-14 text-center">
      {art && <div className="mb-5">{art}</div>}
      <Tag className="text-xl">{title}</Tag>
      {children && <div className="mt-2 max-w-md text-muted">{children}</div>}
      {action && <div className="mt-6 flex flex-wrap justify-center gap-3">{action}</div>}
    </div>
  );
}
export function Crumbs({ items }: { items: { name: string; href?: string }[] }) {
  return (
    <nav aria-label="Breadcrumb" className="no-bar overflow-x-auto py-4 text-sm text-muted">
      <ol className="flex items-center gap-2 whitespace-nowrap">
        {[{ name: "Home", href: "/" }, ...items].map((c, i, all) => (
          <li key={i} className="flex items-center gap-2">
            {i > 0 && <span aria-hidden className="text-line">/</span>}
            {c.href && i < all.length - 1 ? <Link href={c.href} className="hover:text-ink hover:underline">{c.name}</Link> : <span aria-current="page" className="text-ink">{c.name}</span>}
          </li>
        ))}
      </ol>
    </nav>
  );
}
export function Heading({ title, sub, href, cta = "View all", as: Tag = "h2" }: { title: string; sub?: string; href?: string; cta?: string; as?: "h1" | "h2" }) {
  return (
    <div className="mb-5 flex items-end justify-between gap-6">
      <div><Tag className={Tag === "h1" ? "text-[1.625rem] sm:text-[2.125rem]" : "text-[1.375rem] sm:text-[1.625rem]"}>{title}</Tag>{sub && <p className="mt-1.5 max-w-2xl text-muted">{sub}</p>}</div>
      {href && <Link href={href} className="link shrink-0 pb-1">{cta}</Link>}
    </div>
  );
}
