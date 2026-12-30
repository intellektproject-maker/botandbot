"use client";
import { Plus, Trash2 } from "lucide-react";
import dynamic from "next/dynamic";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { useLoad } from "@/components/account/use-load";
import { studio } from "@/components/art";
import { useAction, useShop } from "@/components/shop/provider";
import { Notice, Skeleton } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Check, Input, Select, Textarea } from "@/components/ui/field";
import { api } from "@/lib/api";
import { dayTime, inr, plural, titleCase } from "@/lib/format";
import { Confirm, ImageField, List, Page, Panel, RemoveButton, Status, useRefs, VariantPicker, type Col } from "./ui";

const RichText = dynamic(() => import("./rich-text").then((m) => m.RichText), { ssr: false, loading: () => <Skeleton className="h-60" /> });

export type Field = { name: string; kind: string; required: boolean; max: number | null; default: unknown; options?: string[]; ref?: string; help?: string; readonly?: boolean };
export type Meta = { name: string; label: string; list: string[]; fields: Field[] };
type Row = Record<string, unknown> & { id: number };

const LABELS: Record<string, string> = { parent_id: "Inside", category_id: "Category", product_id: "Product", image_url: "Picture", mobile_image_url: "Phone picture", video_url: "Film", logo_url: "Logo", cover_url: "Cover picture", link_url: "Link", link_label: "Button text", is_active: "On", is_published: "Published", is_featured: "Show on the home page", needs_review: "Needs review", seo_title: "Title for search engines", seo_description: "Description for search engines", art: "Stand-in picture", slug: "Web address", rate: "GST rate", state_codes: "States", hsn: "HSN", ends_at: "Ends", starts_at: "Starts", used_count: "Times used", block_cod_only: "Only block cash on delivery", cod_allowed: "Cash on delivery allowed", gstin: "GSTIN", is_approved: "Approved for the assistant", kind: "Type" };
export const labelOf = (n: string) => LABELS[n] ?? titleCase(n.replace(/_id$/, ""));
/** Pages that belong together share tabs, so nobody has to hunt through a long menu. */
const GROUPS: [string, string][][] = [
  [["/admin/r/categories", "Categories"], ["/admin/r/brands", "Brands"], ["/admin/r/collections", "Collections"], ["/admin/r/tags", "Tags"], ["/admin/r/spec-definitions", "Specification fields"], ["/admin/r/synonyms", "Search synonyms"]],
  [["/admin/inventory", "Stock"], ["/admin/inventory/movements", "Movements"], ["/admin/r/warehouses", "Warehouses"]], [["/admin/purchase-orders", "Purchase orders"], ["/admin/r/suppliers", "Suppliers"]],
  [["/admin/r/coupons", "Coupons"], ["/admin/r/promotions", "Sales and promotions"]], [["/admin/r/pages", "Pages and policies"], ["/admin/r/faqs", "Common questions"]],
  [["/admin/ai", "Drafts"], ["/admin/ai/insights", "Insights"], ["/admin/r/knowledge", "Knowledge"]], [["/admin/r/tax-classes", "GST rates"], ["/admin/r/shipping-rules", "Delivery rates"], ["/admin/r/shipping-restrictions", "Delivery restrictions"]],
];
export const tabsFor = (path: string) => GROUPS.find((g) => g.some(([h]) => h === path))?.map(([href, name]) => ({ href, name }));

function Cell({ f, v, refs }: { f: Field; v: unknown; refs: Record<string, Map<number, string>> }) {
  if (f.kind === "bool") return <Status v={v ? "active" : "archived"} label={v ? "Yes" : "No"} />;
  if (v === null || v === undefined || v === "") return <span className="text-muted">Not set</span>;
  if (f.kind === "ref") return <>{refs[f.ref!]?.get(Number(v)) ?? `No. ${v}`}</>;
  if (f.kind === "datetime") return <span className="num">{dayTime(String(v))}</span>;
  if (f.kind === "money") return <span className="num">{/rate$/.test(f.name) && f.name === "rate" ? `${Number(v)}%` : f.name === "value" ? Number(v) : inr(String(v))}</span>;
  if (Array.isArray(v)) return <span className="line-clamp-1">{v.join(", ")}</span>;
  return <>{f.kind === "select" ? titleCase(String(v)) : String(v)}</>;
}

export function RegistryList({ name }: { name: string }) {
  const meta = useLoad<Meta>(`/admin/r/${name}/meta`), router = useRouter(), cats = useRefs("categories"), m = meta.data;
  if (meta.error) return <Notice tone="bad">{meta.error}</Notice>;
  if (!m) return <Skeleton className="h-96" />;
  const refs = { categories: new Map(cats.map((c) => [c.id, c.label])) }, by = new Map(m.fields.map((f) => [f.name, f]));
  const picture = m.fields.find((f) => f.kind === "image"), art = by.has("art");
  const cols: Col<Row>[] = [
    ...(picture || art ? [{ head: "", cell: (r: Row) => <span className="relative block size-11 overflow-hidden rounded-sm bg-tile">{(!!r[picture?.name ?? ""] || art) && <Image src={(r[picture?.name ?? ""] as string) || studio(String(r.art))} alt="" fill sizes="44px" className="object-cover" />}</span> }] : []),
    ...m.list.map((n, i): Col<Row> => ({ head: labelOf(n), wide: i === 0, num: ["money", "int"].includes(by.get(n)?.kind ?? ""), cell: (r) => i === 0 ? <Link href={`/admin/r/${name}/${r.id}`} className="font-medium hover:text-link">{String(r[n] ?? "") || "Untitled"}</Link> : <Cell f={by.get(n)!} v={r[n]} refs={refs} /> })),
  ];
  return <Page title={m.label} tabs={tabsFor(`/admin/r/${name}`)} actions={<Button asChild><Link href={`/admin/r/${name}/new`}><Plus className="size-4.5" aria-hidden />Add new</Link></Button>}><List<Row> path={`/admin/r/${name}`} cols={cols} search={`Search ${m.label.toLowerCase()}`} onRow={(r) => router.push(`/admin/r/${name}/${r.id}`)} empty="Nothing here yet. Use “Add new” to create the first one." /></Page>;
}

const blankOf = (f: Field) => f.default ?? (["list", "json", "states"].includes(f.kind) ? [] : f.kind === "bool" ? false : f.kind === "select" ? f.options?.[0] ?? "" : "");
const localTime = (v: unknown) => { if (!v) return ""; const d = new Date(String(v)); return new Date(d.getTime() + 330 * 60000).toISOString().slice(0, 16); }; // shown and saved in India time

export function RegistryForm({ name, id }: { name: string; id: string }) {
  const fresh = id === "new", meta = useLoad<Meta>(`/admin/r/${name}/meta`), row = useLoad<Row>(fresh ? null : `/admin/r/${name}/${id}`), router = useRouter(), { busy, run, error, errorFor } = useAction();
  const [form, setForm] = useState<Record<string, unknown> | null>(null), [dirty, setDirty] = useState(false), m = meta.data;
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { if (m && (fresh || row.data)) setForm(Object.fromEntries(m.fields.map((f) => [f.name, fresh ? blankOf(f) : row.data![f.name] ?? blankOf(f)]))); }, [m, row.data, fresh]);
  useEffect(() => { if (!dirty) return; const stop = (e: BeforeUnloadEvent) => e.preventDefault(); addEventListener("beforeunload", stop); return () => removeEventListener("beforeunload", stop); }, [dirty]);
  if (meta.error || row.error) return <Notice tone="bad">{meta.error || row.error}</Notice>;
  if (!m || !form) return <Skeleton className="h-96" />;
  const set = (k: string, v: unknown) => { setForm((x) => ({ ...x!, [k]: v })); setDirty(true); }, title = String(form.name ?? form.title ?? form.label ?? form.question ?? form.code ?? form.term ?? "");
  const side = (f: Field) => ["bool", "image"].includes(f.kind) || ["position", "slug", "placement", "theme", "kind", "priority", "art", "seo_title", "seo_description", "used_count"].includes(f.name);
  const main = m.fields.filter((f) => !side(f)), aside = m.fields.filter(side);
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    const body = Object.fromEntries(m.fields.filter((f) => !f.readonly).map((f) => [f.name, form[f.name]]));
    const r = await run(() => api<Row>(fresh ? "POST" : "PUT", `/admin/r/${name}${fresh ? "" : `/${id}`}`, { body }));
    if (r) { setDirty(false); toast.success("Saved. The store shows it within a minute."); if (fresh) router.replace(`/admin/r/${name}/${r.id}`); else row.setData(r); }
  };
  return (
    <form method="post" onSubmit={save}>
      <Page title={fresh ? `New in ${m.label.toLowerCase()}` : title || m.label} back={{ href: `/admin/r/${name}`, name: m.label }}
        actions={<>{!fresh && <Confirm label={<><Trash2 className="size-4" aria-hidden />Delete</>} title={`Delete ${title || "this"}?`} yes="Delete" danger onYes={async () => { await api("DELETE", `/admin/r/${name}/${id}`); toast.success("Deleted"); router.replace(`/admin/r/${name}`); }}>This cannot be undone. If something else uses it, we keep it and tell you.</Confirm>}<Button type="submit" busy={busy}>Save</Button></>}>
        {error && !error.field && <Notice tone="bad" className="mb-4">{error.message}</Notice>}
        <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[1fr_340px]">
          <Panel><div className="grid grid-cols-1 gap-5 sm:grid-cols-2">{main.map((f) => <div key={f.name} className={["textarea", "html", "json", "list", "states"].includes(f.kind) || ["title", "name", "question", "label"].includes(f.name) ? "sm:col-span-2" : ""}><FieldInput f={f} value={form[f.name]} set={(v) => set(f.name, v)} error={errorFor(f.name)} /></div>)}</div></Panel>
          {aside.length > 0 && <Panel className="space-y-5">{aside.map((f) => <FieldInput key={f.name} f={f} value={form[f.name]} set={(v) => set(f.name, v)} error={errorFor(f.name)} />)}</Panel>}
        </div>
        {name === "projects" && !fresh && <TemplateParts id={id} />}
      </Page>
    </form>
  );
}

function FieldInput({ f, value, set, error }: { f: Field; value: unknown; set: (v: unknown) => void; error: string | null }) {
  const { store } = useShop(), refs = useRefs(f.kind === "ref" && f.ref !== "products" ? f.ref : undefined), label = labelOf(f.name), base = { label, hint: f.help, error, required: f.required && f.name !== "slug", disabled: f.readonly }, text = value === null || value === undefined ? "" : String(value);
  if (f.name === "slug") return <Input {...base} required={false} value={text} onChange={(e) => set(e.target.value)} hint="Leave empty and we make one from the name." className="font-mono text-sm" />;
  switch (f.kind) {
    case "bool": return <Check label={label} hint={f.help} checked={!!value} onChange={(e) => set(e.target.checked)} />;
    case "image": return <ImageField label={label} value={text} onChange={set} hint={f.help} error={error} />;
    case "html": return <RichText label={label} value={text} onChange={set} />;
    case "textarea": return <Textarea {...base} rows={f.name === "description" || f.name === "body" ? 6 : 3} value={text} onChange={(e) => set(e.target.value)} />;
    case "select": return f.name === "art" ? <div className="flex items-end gap-3"><Select {...base} wrap="flex-1" value={text} onChange={(e) => set(e.target.value)}>{f.options!.map((o) => <option key={o} value={o}>{titleCase(o.replace(/-/g, " "))}</option>)}</Select><span className="relative size-14 shrink-0 rounded-sm bg-tile"><Image src={studio(text)} alt="" fill sizes="56px" className="object-contain" /></span></div> : <Select {...base} value={text} onChange={(e) => set(e.target.value)}>{f.options!.map((o) => <option key={o} value={o}>{titleCase(o)}</option>)}</Select>;
    case "int": case "money": return <Input {...base} type="number" step={f.kind === "int" ? 1 : "0.01"} inputMode="decimal" value={text} onChange={(e) => set(e.target.value)} />;
    case "datetime": return <Input {...base} type="datetime-local" value={/[zZ+]/.test(text) ? localTime(text) : text} onChange={(e) => set(e.target.value)} hint={f.help ?? "India time"} />;
    case "date": return <Input {...base} type="date" value={text} onChange={(e) => set(e.target.value)} />;
    case "ref": return f.ref === "products" ? <ProductRef label={label} value={value ? Number(value) : null} set={set} /> : <Select {...base} value={text} onChange={(e) => set(e.target.value ? Number(e.target.value) : null)}><option value="">None</option>{refs.map((r) => <option key={r.id} value={r.id}>{r.label}</option>)}</Select>;
    case "state": return <Select {...base} value={text} onChange={(e) => set(e.target.value)}><option value="">Choose</option>{store.states.map((s) => <option key={s.code} value={s.code}>{s.name}</option>)}</Select>;
    case "states": { const on = new Set(value as string[]); return <fieldset><legend className="mb-1.5 text-sm font-semibold">{label}</legend><div className="grid max-h-52 grid-cols-2 overflow-y-auto rounded-md border p-3 sm:grid-cols-3">{store.states.map((s) => <Check key={s.code} label={s.name} checked={on.has(s.code)} onChange={() => { if (on.has(s.code)) on.delete(s.code); else on.add(s.code); set([...on]); }} />)}</div>{f.help && <p className="mt-1.5 text-sm text-muted">{f.help}</p>}</fieldset>; }
    case "list": return <ListField label={label} hint={f.help} value={value as string[]} set={set} />;
    case "json": return <RowsField label={label} keys={f.name === "connections" ? ["from", "to", "note"] : ["title", "url"]} value={value as Record<string, string>[]} set={set} />;
    default: return <Input {...base} value={text} maxLength={f.max ?? undefined} onChange={(e) => set(e.target.value)} />;
  }
}
export function ListField({ label, value, set, hint }: { label: string; value: string[]; set: (v: string[]) => void; hint?: string }) {
  const [raw, setRaw] = useState((value ?? []).join("\n"));
  return <Textarea label={label} rows={Math.min(8, Math.max(3, (value ?? []).length + 1))} value={raw} hint={`${hint ? `${hint}. ` : ""}One on each line.`} onChange={(e) => { setRaw(e.target.value); set(e.target.value.split("\n").map((x) => x.trim()).filter(Boolean)); }} />;
}
export function RowsField({ label, keys, value, set }: { label: string; keys: string[]; value: Record<string, string>[]; set: (v: Record<string, string>[]) => void }) {
  const rows = value ?? [];
  return (
    <fieldset className="min-w-0"><legend className="mb-1.5 text-sm font-semibold">{label}</legend><div className="space-y-2">
      {rows.map((r, i) => <div key={i} className="flex items-center gap-2">{keys.map((k) => <input key={k} aria-label={`${titleCase(k)}, row ${i + 1}`} placeholder={titleCase(k)} value={r[k] ?? ""} onChange={(e) => set(rows.map((x, n) => (n === i ? { ...x, [k]: e.target.value } : x)))} className="h-10 min-w-0 flex-1 rounded-md border bg-bg px-3 text-[length:var(--body)] outline-none focus:border-link" />)}<RemoveButton label={`Remove row ${i + 1}`} onClick={() => set(rows.filter((_, n) => n !== i))} /></div>)}
      <Button size="sm" variant="outline" onClick={() => set([...rows, Object.fromEntries(keys.map((k) => [k, ""]))])}><Plus className="size-4" aria-hidden />Add a row</Button></div></fieldset>
  );
}
export function ProductRef({ label, value, set }: { label: string; value: number | null; set: (v: number | null) => void }) {
  const [name, setName] = useState("");
  useEffect(() => { if (value) api<{ name: string }[]>("GET", `/admin/variants?product_id=${value}`).then((r) => setName(r[0]?.name ?? `Product ${value}`)).catch(() => {}); }, [value]);
  return value ? <div><span className="mb-1.5 block text-sm font-semibold">{label}</span><div className="flex h-11 items-center justify-between rounded-md border bg-surface pl-3.5 pr-1"><span className="truncate">{name || "Loading"}</span><RemoveButton label={`Clear ${label.toLowerCase()}`} onClick={() => set(null)} /></div></div> : <VariantPicker label={label} onPick={(v) => { setName(v.name); set(v.product_id); }} />;
}

type TPart = { variant_id: number | null; name: string; product: string | null; sku: string; qty: number; reason: string; is_optional: boolean };
function TemplateParts({ id }: { id: string }) {
  const q = useLoad<TPart[]>(`/admin/projects/${id}/parts`), { busy, run } = useAction(), rows = q.data ?? [], edit = (i: number, p: Partial<TPart>) => q.setData(rows.map((r, n) => (n === i ? { ...r, ...p } : r)));
  return (
    <Panel title="Parts" className="mt-4" action={<Button size="sm" busy={busy} onClick={async () => { const r = await run(() => api("PUT", `/admin/projects/${id}/parts`, { body: rows.map(({ variant_id, name, qty, reason, is_optional }) => ({ variant_id, name, qty, reason, is_optional })) })) as { also_linked: number } | undefined; if (r) toast.success(r.also_linked ? `Parts saved. ${plural(r.also_linked, "part")} in other projects ${r.also_linked === 1 ? "was" : "were"} linked too.` : "Parts saved"); }}>Save parts</Button>}>
      {rows.some((r) => !r.variant_id) && <Notice className="mb-3">Shoppers see the parts you don&rsquo;t sell yet by name, without a price. When you add one, choose it here. The same part in your other projects is filled in too.</Notice>}
      <ul className="mb-4 divide-y">{rows.map((r, i) => <li key={`${r.variant_id}-${r.name}`} className="grid grid-cols-1 items-center gap-2 py-2.5 sm:grid-cols-[1fr_80px_1.2fr_auto_auto]"><span><span className="block font-medium">{r.product ?? r.name}</span>{r.variant_id ? <span className="font-mono text-xs text-muted">{r.sku}</span> : <span className="text-sm text-warn">Not in your store yet</span>}</span><Input label={`Quantity of ${r.name}`} hideLabel type="number" min={1} value={r.qty} onChange={(e) => edit(i, { qty: Number(e.target.value) || 1 })} /><Input label={`Why ${r.name}`} hideLabel placeholder="Why the build needs it" value={r.reason} onChange={(e) => edit(i, { reason: e.target.value })} /><Check label="Optional" checked={r.is_optional} onChange={(e) => edit(i, { is_optional: e.target.checked })} /><RemoveButton label={`Remove ${r.name}`} onClick={() => q.setData(rows.filter((_, n) => n !== i))} />{!r.variant_id && <div className="sm:col-span-5 sm:max-w-md"><VariantPicker label={`Choose your product for ${r.name}`} hideLabel placeholder="Choose your product: name or SKU" onPick={(v) => edit(i, { variant_id: v.id, product: v.name, sku: v.sku })} /></div>}</li>)}</ul>
      <VariantPicker label="Add a part" onPick={(v) => { if (!rows.some((r) => r.variant_id === v.id)) q.setData([...rows, { variant_id: v.id, name: v.name, product: v.name, sku: v.sku, qty: 1, reason: "", is_optional: false }]); }} />
    </Panel>
  );
}
