"use client";
import { ArrowLeft, ImageUp, LoaderCircle, Search, Trash2, X } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { toast } from "sonner";
import { useLoad } from "@/components/account/use-load";
import { Badge, Empty, Notice, Skeleton, type Tone } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/field";
import { Overlay } from "@/components/ui/overlay";
import { api, message } from "@/lib/api";
import { cn, inr, titleCase } from "@/lib/format";
import type { Money } from "@/lib/types";

export function Page({ title, sub, back, actions, tabs, children }: { title: React.ReactNode; sub?: React.ReactNode; back?: { href: string; name: string }; actions?: React.ReactNode; tabs?: { href: string; name: string }[]; children: React.ReactNode }) {
  const path = usePathname();
  return (
    <>
      {back && <Link href={back.href} className="mb-2 inline-flex min-h-8 items-center gap-1.5 text-sm text-muted hover:text-ink"><ArrowLeft className="size-4" aria-hidden />{back.name}</Link>}
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3"><div className="min-w-0"><h1 className="text-2xl">{title}</h1>{sub && <p className="mt-1 max-w-3xl text-muted">{sub}</p>}</div>{actions && <div className="flex min-w-0 max-w-full flex-wrap gap-2">{actions}</div>}</div>
      {tabs && <nav aria-label="Related pages" className="no-bar mb-5 flex gap-5 overflow-x-auto border-b">{tabs.map((t) => <Link key={t.href} href={t.href} aria-current={path === t.href ? "page" : undefined} className="-mb-px flex min-h-11 items-center whitespace-nowrap border-b-2 border-transparent font-medium text-muted hover:text-ink aria-[current=page]:border-brand aria-[current=page]:text-ink">{t.name}</Link>)}</nav>}
      {children}
    </>
  );
}
export const Panel = ({ title, action, children, className, id }: { title?: React.ReactNode; action?: React.ReactNode; children: React.ReactNode; className?: string; id?: string }) => (
  <section id={id} className={cn("panel scroll-mt-20 p-4 sm:p-5", className)}>{title && <div className="mb-4 flex items-center justify-between gap-3"><h2 className="text-[1.0625rem]">{title}</h2>{action}</div>}{children}</section>
);

const TONES: Record<string, Tone> = {
  active: "ok", approved: "ok", paid: "ok", captured: "ok", delivered: "ok", processed: "ok", received: "ok", sent: "ok", accepted: "ok", completed: "ok", resolved: "ok", refunded: "neutral", converted: "ok",
  pending: "warn", pending_payment: "warn", requested: "warn", open: "warn", low: "warn", partial: "warn", partially_refunded: "warn", draft: "neutral", queued: "neutral", created: "neutral", cod_pending: "warn", retry: "warn",
  failed: "bad", payment_failed: "bad", cancelled: "neutral", rejected: "bad", declined: "neutral", archived: "neutral", ndr: "bad", rto: "bad", lost: "bad", out: "bad",
  attempted: "warn", authorized: "warn", expired: "neutral", ignored: "neutral", rto_delivered: "neutral", waiting: "neutral", hidden: "neutral",
};
export const Status = ({ v, label }: { v: string; label?: string }) => <Badge tone={TONES[v] ?? "neutral"}>{label ?? titleCase(v)}</Badge>;

export type Col<T> = { head: string; cell: (r: T) => React.ReactNode; num?: boolean; wide?: boolean };
export type Paged<T> = { items: T[]; total: number; page: number; pages: number };
export type Filter = { key: string; label: string; options: [string, string][]; start?: string };

export function Table<T>({ rows, cols, onRow, caption }: { rows: T[]; cols: Col<T>[]; onRow?: (r: T) => void; caption?: string }) {
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={caption || "Table"}><table className="w-full min-w-max border-collapse text-[length:var(--body)]">{caption && <caption className="sr-only">{caption}</caption>}
      <thead><tr className="border-b text-left text-[13px] text-muted">{cols.map((c, i) => <th key={i} scope="col" className={cn("whitespace-nowrap px-3 py-2.5 font-medium first:pl-4 last:pr-4", c.num && "text-right")}>{c.head}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={(r as { id?: number }).id ?? i} onClick={onRow ? (e) => { if (!(e.target as HTMLElement).closest("a,button,input,select,label")) onRow(r); } : undefined} className={cn("border-b last:border-0", onRow && "cursor-pointer hover:bg-surface")}>{cols.map((c, n) => <td key={n} className={cn("px-3 py-2.5 align-middle first:pl-4 last:pr-4", c.num && "num text-right", c.wide ? "min-w-56 max-w-md" : "")}>{c.cell(r)}</td>)}</tr>)}</tbody>
    </table></div>
  );
}

/** A list that searches, filters and pages. All of it lives in the address, so Back works and a view can be shared with a colleague. */
export function List<T>({ path, cols, filters = [], search, empty, onRow, below, version = 0 }: { path: string; cols: Col<T>[]; filters?: Filter[]; search?: string; empty: React.ReactNode; onRow?: (r: T) => void; below?: (reload: () => void) => React.ReactNode; version?: number }) {
  const params = useSearchParams(), here = usePathname(), router = useRouter(), [q, setQ] = useState(params.get("q") ?? "");
  const query = new URLSearchParams();
  if (search && params.get("q")) query.set("q", params.get("q")!);
  for (const f of filters) { const v = params.get(f.key) ?? f.start ?? ""; if (v) query.set(f.key, v); }
  if (params.get("page")) query.set("page", params.get("page")!);
  const load = useLoad<Paged<T>>(`${path}${path.includes("?") ? "&" : "?"}${query}`), d = load.data, seen = useRef(version);
  useEffect(() => { if (version !== seen.current) { seen.current = version; load.reload(); } }, [version, load]);
  const go = (k: string, v: string) => { const p = new URLSearchParams(params.toString()); if (v) p.set(k, v); else p.delete(k); if (k !== "page") p.delete("page"); router.replace(`${here}${p.size ? `?${p}` : ""}`, { scroll: false }); };
  return (
    <>
      <div className="panel overflow-hidden">
        {(search || filters.length > 0) && (
          <div className="flex flex-wrap items-center gap-2.5 border-b p-3">
            {search && <form role="search" onSubmit={(e) => { e.preventDefault(); go("q", q.trim()); }} className="flex h-10 min-w-52 flex-1 items-center rounded-md border px-3 focus-within:border-link sm:max-w-sm"><Search className="size-4 text-muted" aria-hidden /><input value={q} onChange={(e) => { setQ(e.target.value); if (!e.target.value) go("q", ""); }} aria-label={search} placeholder={search} className="h-full min-w-0 flex-1 bg-transparent px-2.5 text-[length:var(--body)] outline-none placeholder:text-muted" /></form>}
            {filters.map((f) => <label key={f.key} className="flex items-center gap-2 text-sm"><span className="text-muted">{f.label}</span><select value={params.get(f.key) ?? f.start ?? ""} onChange={(e) => go(f.key, e.target.value)} className="h-10 max-w-52 rounded-md border bg-bg px-2 text-[length:var(--body)]">{f.options.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>)}
            <span className="num ml-auto flex items-center gap-2 text-sm text-muted" role="status">{load.loading && <LoaderCircle className="size-4 animate-spin" aria-label="Loading" />}{d && `${d.total.toLocaleString("en-IN")} found`}</span>
          </div>
        )}
        {load.error ? <div className="p-4"><Notice tone="bad">{load.error}</Notice></div> : !d ? <div className="space-y-2 p-4">{[1, 2, 3, 4, 5].map((x) => <Skeleton key={x} className="h-11" />)}</div>
          : d.items.length === 0 ? <div className="px-4 py-14 text-center text-muted">{empty}</div> : <Table rows={d.items} cols={cols} onRow={onRow} />}
        {d && d.pages > 1 && <nav aria-label="Pages" className="flex items-center justify-end gap-2 border-t p-3"><span className="num mr-2 text-sm text-muted">Page {d.page} of {d.pages}</span><Button size="sm" variant="outline" disabled={d.page <= 1} onClick={() => go("page", String(d.page - 1))}>Previous</Button><Button size="sm" variant="outline" disabled={d.page >= d.pages} onClick={() => go("page", String(d.page + 1))}>Next</Button></nav>}
      </div>
      {below?.(load.reload)}
    </>
  );
}

/** Ask before anything that cannot be undone, and say plainly what will happen. */
export function Confirm({ label, title, children, yes, danger, onYes, disabled, variant, size, reason }: { label: React.ReactNode; title: string; children?: React.ReactNode; yes: string; danger?: boolean; onYes: (reason: string) => Promise<unknown>; disabled?: boolean; variant?: "outline" | "ghost" | "danger" | "primary"; size?: "sm" | "md"; reason?: string }) {
  const [open, setOpen] = useState(false), [busy, setBusy] = useState(false), [why, setWhy] = useState("");
  return (
    <>
      <Button variant={variant ?? "outline"} size={size ?? "md"} disabled={disabled} onClick={() => setOpen(true)}>{label}</Button>
      <Overlay open={open} onOpenChange={setOpen} title={title}>
        <form method="post" onSubmit={async (e) => { e.preventDefault(); setBusy(true); const ok = await onYes(why.trim()).then(() => true, (x) => { toast.error(message(x)); return false; }); setBusy(false); if (ok) { setOpen(false); setWhy(""); } }}>
          <div className="text-muted">{children}</div>
          {reason && <Input wrap="mt-4" label={reason} required minLength={3} maxLength={300} value={why} onChange={(e) => setWhy(e.target.value)} autoFocus />}
          <div className="mt-6 flex justify-end gap-2"><Button variant="outline" onClick={() => setOpen(false)}>Go back</Button><Button type="submit" busy={busy} variant={danger ? "danger" : "primary"}>{yes}</Button></div>
        </form>
      </Overlay>
    </>
  );
}

export const isFilm = (f: File) => f.type === "video/mp4" || /\.mp4$/i.test(f.name);
/** Uploads a picture, or a film for the home banner. */
export async function uploadMedia(file: File) {
  if (!isFilm(file)) return uploadImage(file);
  if (file.size > 12 * 1024 * 1024) throw new Error(`${file.name} is over 12 MB. Export it smaller, best under 4 MB.`);
  const form = new FormData(); form.append("file", file);
  return (await api<{ url: string }>("POST", "/admin/uploads/film", { form })).url;
}
export async function uploadImage(file: File) {
  if (file.size > 8 * 1024 * 1024) throw new Error(`${file.name} is over 8 MB. Save it as JPG or WebP, or make it smaller.`);
  const form = new FormData(); form.append("file", file);
  return (await api<{ url: string }>("POST", "/admin/uploads/image", { form })).url;
}
export function ImageField({ label, value, onChange, hint, error, wide, required }: { label: string; value: string; onChange: (v: string) => void; hint?: string; error?: string | null; wide?: boolean; required?: boolean }) {
  const id = useId(), [busy, setBusy] = useState(false), [over, setOver] = useState(false);
  const take = async (f?: File | null) => { if (!f) return; setBusy(true); try { onChange(await uploadImage(f)); } catch (e) { toast.error(message(e)); } setBusy(false); };
  return (
    <div><span className="mb-1.5 block text-sm font-semibold">{label}{!required && <span className="font-normal text-muted"> (optional)</span>}</span>
      <label htmlFor={id} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); void take(e.dataTransfer.files[0]); }}
        className={cn("relative flex cursor-pointer items-center justify-center overflow-hidden rounded-md border border-dashed bg-surface text-center transition focus-within:border-link hover:border-ink/40", wide ? "aspect-[12/5] w-full" : "aspect-[4/3] w-full max-w-60", over && "border-brand bg-tile", error && "border-bad")}>
        {value ? <Image src={value} alt="" fill sizes="480px" className="object-contain" /> : <span className="flex flex-col items-center gap-1.5 p-4 text-sm text-muted"><ImageUp className="size-6" aria-hidden />Drop a picture here or choose a file</span>}
        {busy && <span className="absolute inset-0 grid place-items-center bg-bg/75"><LoaderCircle className="size-6 animate-spin" aria-label="Uploading" /></span>}
        <input id={id} type="file" aria-label={label} accept="image/jpeg,image/png,image/webp" className="sr-only" onChange={(e) => { void take(e.target.files?.[0]); e.target.value = ""; }} />
      </label>
      {value && <button type="button" onClick={() => onChange("")} className="mt-1.5 inline-flex min-h-8 items-center gap-1.5 text-sm text-muted hover:text-bad"><Trash2 className="size-4" aria-hidden />Remove</button>}
      {error ? <p role="alert" className="mt-1 text-sm font-medium text-bad">{error}</p> : hint && <p className="mt-1 text-sm text-muted">{hint}</p>}
    </div>
  );
}

export type PickedVariant = { id: number; product_id: number; sku: string; name: string; price: Money; stock: number; kind: string };
/** Finds a product by name, SKU or barcode. A USB barcode scanner works here, because it types and presses Enter. */
export function VariantPicker({ label, onPick, hideLabel, placeholder = "Name, SKU or barcode" }: { label: string; onPick: (v: PickedVariant) => void; hideLabel?: boolean; placeholder?: string }) {
  const [q, setQ] = useState(""), [found, setFound] = useState<PickedVariant[]>([]), id = useId(), [at, setAt] = useState(0);
  useEffect(() => { const v = q.trim(); if (v.length < 2) return; const c = new AbortController(), t = setTimeout(() => api<PickedVariant[]>("GET", `/admin/variants?q=${encodeURIComponent(v)}`, { signal: c.signal }).then((r) => { setFound(r); setAt(0); }).catch(() => {}), 160); return () => { clearTimeout(t); c.abort(); }; }, [q]);
  const show = q.trim().length > 1 && found.length > 0, pick = (v: PickedVariant) => { onPick(v); setQ(""); setFound([]); };
  return (
    <div className="relative"><Input label={label} hideLabel={hideLabel} required={hideLabel} value={q} onChange={(e) => setQ(e.target.value)} placeholder={placeholder} autoComplete="off" role="combobox" aria-expanded={show} aria-controls={id}
      onKeyDown={(e) => { if (e.key === "ArrowDown") { e.preventDefault(); setAt((n) => Math.min(found.length - 1, n + 1)); } else if (e.key === "ArrowUp") { e.preventDefault(); setAt((n) => Math.max(0, n - 1)); } else if (e.key === "Enter") { e.preventDefault(); if (show && found[at]) pick(found[at]); } else if (e.key === "Escape") setQ(""); }} />
      {show && <ul id={id} role="listbox" className="absolute inset-x-0 top-full z-20 mt-1 max-h-72 overflow-y-auto rounded-md border bg-bg py-1 shadow-lift">{found.map((v, i) => <li key={v.id} role="option" aria-selected={i === at} onPointerDown={(e) => { e.preventDefault(); pick(v); }} onPointerMove={() => setAt(i)} className={cn("flex cursor-pointer items-center gap-3 px-3 py-2", i === at && "bg-tile")}><span className="min-w-0 flex-1"><span className="block truncate">{v.name}</span><span className="font-mono text-xs text-muted">{v.sku}</span></span><span className="num text-right text-sm">{inr(v.price)}<span className="block text-muted">{v.kind === "kit" ? "Kit" : `${v.stock} in stock`}</span></span></li>)}</ul>}
    </div>
  );
}
export const RemoveButton = ({ onClick, label }: { onClick: () => void; label: string }) => <button type="button" onClick={onClick} aria-label={label} className="grid size-9 place-items-center rounded-md text-muted hover:bg-bad-bg hover:text-bad"><X className="size-4" /></button>;
export const Nothing = ({ children }: { children: React.ReactNode }) => <Empty title="Nothing here yet">{children}</Empty>;
export type Ref = { id: number; label: string; slug?: string };
const kept = new Map<string, Promise<Ref[]>>();
export function useRefs(name: string | undefined) {
  const [rows, setRows] = useState<Ref[]>([]);
  useEffect(() => { if (!name) return; let live = true; if (!kept.has(name)) { const p = api<Ref[]>("GET", `/admin/refs/${name}`); kept.set(name, p); p.catch(() => kept.delete(name)); setTimeout(() => kept.delete(name), 20_000); } kept.get(name)!.then((r) => { if (live) setRows(r); }).catch(() => {}); return () => { live = false; }; }, [name]);
  return rows;
}
