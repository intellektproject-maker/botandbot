"use client";
import { Barcode, FileDown, FileUp, GripVertical, Plus, Trash2 } from "lucide-react";
import dynamic from "next/dynamic";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Load } from "@/components/account/load";
import { useLoad } from "@/components/account/use-load";
import { studio } from "@/components/art";
import { useAction } from "@/components/shop/provider";
import { Badge, Notice, Skeleton } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Check, Input, Select, Textarea } from "@/components/ui/field";
import { api, download, message } from "@/lib/api";
import { cn, inr, plural, titleCase } from "@/lib/format";
import type { Money } from "@/lib/types";
import { save } from "./orders";
import { CopyButton } from "./pictures";
import { ListField, RowsField } from "./registry";
import { useCan } from "./shell";
import { Confirm, List, Page, Panel, RemoveButton, Status, Table, uploadImage, useRefs, VariantPicker, type Col } from "./ui";

const RichText = dynamic(() => import("./rich-text").then((m) => m.RichText), { ssr: false, loading: () => <Skeleton className="h-60" /> });
const CLEAN = "Replace only the background with pure white, colour #FFFFFF. Keep the product exactly as it is: same shape, colour, pins, connectors, printed text and proportions. Do not add, remove or redraw any part. Add one soft natural shadow under the product. Centre it in a square frame with an 8 percent margin, 1600 x 1600.";

type Row = { id: number; name: string; slug: string; kind: string; status: string; category: string; brand: string; sku: string; variants: number; price: Money; sale_price: Money | null; stock: number | null; low: boolean; image: string | null; art: string; is_demo: boolean };
export function Products() {
  const router = useRouter(), can = useCan(), cats = useRefs("categories"), edit = can("products.manage");
  const cols: Col<Row>[] = [
    { head: "", cell: (p) => <span className="relative block size-12 overflow-hidden rounded-sm bg-tile"><Image src={p.image ?? studio(p.art)} alt="" fill sizes="48px" className="object-contain" /></span> },
    { head: "Product", wide: true, cell: (p) => <>{edit ? <Link href={`/admin/products/${p.id}`} className="line-clamp-1 font-medium hover:text-link">{p.name}</Link> : <span className="line-clamp-1 font-medium">{p.name}</span>}<span className="text-sm text-muted"><span className="font-mono text-xs">{p.sku}</span>{p.variants > 1 && `, ${p.variants} options`}{p.kind === "kit" && ", kit"}</span></> },
    { head: "Category", cell: (p) => <span className="text-muted">{p.category}</span> },
    { head: "Price", num: true, cell: (p) => p.sale_price ? <>{inr(p.sale_price)}<s className="block text-sm text-muted">{inr(p.price)}</s></> : inr(p.price) },
    { head: "Stock", num: true, cell: (p) => p.stock === null ? <span className="text-muted">From parts</span> : p.stock <= 0 ? <Status v="out" label="Out" /> : p.low ? <Status v="low" label={`${p.stock} left`} /> : p.stock },
    { head: "Status", cell: (p) => <span className="flex gap-1.5"><Status v={p.status} label={p.status === "active" ? "On sale" : undefined} />{p.is_demo && <Badge>Sample</Badge>}</span> },
  ];
  return (
    <Page title="Products" actions={edit && <><Button variant="outline" asChild><Link href="/admin/products/import"><FileUp className="size-4" aria-hidden />Import from Excel</Link></Button><Button asChild><Link href="/admin/products/new"><Plus className="size-4.5" aria-hidden />Add product</Link></Button></>}>
      <List<Row> path="/admin/products" cols={cols} search="Name, SKU, model or barcode" onRow={edit ? (p) => router.push(`/admin/products/${p.id}`) : undefined} empty="No products match."
        filters={[{ key: "status", label: "Status", options: [["", "All"], ["active", "On sale"], ["draft", "Draft"], ["archived", "Archived"]] }, { key: "kind", label: "Type", options: [["", "All"], ["simple", "Parts"], ["kit", "Kits"]] }, { key: "category_id", label: "Category", options: [["", "All"], ...cats.map((c): [string, string] => [String(c.id), c.label])] }]} />
    </Page>
  );
}

type Tier = { min_qty: number | string; unit_price: string };
type V = { id?: number; sku: string; barcode: string | null; title: string; options: Record<string, string>; price: string; sale_price: string | null; cost_price: string | null; min_qty: number | string; max_qty: number | string; low_stock_threshold: number | string; is_active: boolean; tiers: Tier[]; stock?: number };
type KitRow = { variant_id: number; qty: number; is_optional: boolean; max_qty: number; alternatives: number[]; note: string; name: string; sku: string };
type P = Record<string, unknown> & {
  id?: number; name: string; slug: string; kind: "simple" | "kit"; status: string; brand_id: number | null; category_id: number | string; tax_class_id: number | string; hsn_code: string; description: string; electrical: Record<string, unknown>; package_contents: string[]; pin_configuration: Record<string, string>[];
  variants: V[]; images: { url: string; alt: string }[]; documents: { kind: string; title: string; url: string }[]; specs: Record<string, string>; tags: string[]; collections: number[]; kit_items: KitRow[]; links: { target_id: number; kind: string; name?: string }[]; is_demo?: boolean;
};
const variant = (): V => ({ sku: "", barcode: null, title: "", options: {}, price: "", sale_price: null, cost_price: null, min_qty: 1, max_qty: 100, low_stock_threshold: 5, is_active: true, tiers: [] });
const BLANK: P = { name: "", slug: "", kind: "simple", status: "draft", brand_id: null, category_id: "", tax_class_id: "", hsn_code: "", model_number: "", short_description: "", description: "", video_url: null, voltage: "", current: "", power_rating: "", dimensions: "", weight: "", material: "", compatibility: "", electrical: {}, package_contents: [], pin_configuration: [], sample_code: "", manufacturer: "", importer: "", net_quantity: "", country_of_origin: "", warranty: "", art: null, ship_weight_g: 100, ship_length_cm: "10", ship_width_cm: "10", ship_height_cm: "5", shipping_class: "standard", kit_discount_pct: "0", seo_title: null, seo_description: null, variants: [variant()], images: [], documents: [], specs: {}, tags: [], collections: [], kit_items: [], links: [] };
const SECTIONS = [["basics", "Basics"], ["photos", "Photos"], ["price", "Price and SKU"], ["kit", "Kit parts"], ["details", "Description"], ["specs", "Specifications"], ["match", "Compatibility check"], ["files", "Files and code"], ["ship", "Delivery and tax"], ["show", "Where it appears"], ["search", "Search engines"]] as const;

export function ProductPage({ id }: { id: string }) {
  const q = useLoad<P>(id === "new" ? null : `/admin/products/${id}`);
  if (id === "new") return <ProductForm start={BLANK} />;
  return <Load q={q}>{(p) => <ProductForm key={String(p.id)} start={p} onSaved={q.setData} />}</Load>;
}

function ProductForm({ start, onSaved }: { start: P; onSaved?: (p: P) => void }) {
  const [p, setP] = useState<P>(start), [dirty, setDirty] = useState(false), { busy, run, error, errorFor } = useAction(), router = useRouter(), can = useCan();
  const cats = useRefs("categories"), brands = useRefs("brands"), taxes = useRefs("tax-classes"), groups = useRefs("collections"), specs = useLoad<{ items: { id: number; key: string; label: string; unit: string; group: string }[] }>("/admin/r/spec-definitions?per_page=500"), fresh = !p.id;
  useEffect(() => { if (!dirty) return; const stop = (e: BeforeUnloadEvent) => e.preventDefault(); addEventListener("beforeunload", stop); return () => removeEventListener("beforeunload", stop); }, [dirty]);
  const set = (k: string, v: unknown) => { setP((x) => ({ ...x, [k]: v })); setDirty(true); };
  const text = (k: string, label: string, more: Partial<React.ComponentProps<typeof Input>> = {}) => <Input label={label} value={(p[k] as string | number | null) ?? ""} onChange={(e) => set(k, e.target.value)} error={errorFor(k)} {...more} />;
  const submit = async (status?: string) => {
    const nn = (v: unknown) => (v === "" || v === undefined ? null : v);
    const body = { ...p, status: status ?? p.status, brand_id: nn(p.brand_id), video_url: nn(p.video_url), seo_title: nn(p.seo_title), seo_description: nn(p.seo_description),
      variants: p.variants.map(({ stock: _stock, ...v }) => ({ ...v, barcode: nn(v.barcode), sale_price: nn(v.sale_price), cost_price: nn(v.cost_price) })), pin_configuration: p.pin_configuration.filter((r) => r.pin), kit_items: p.kit_items.map(({ name: _n, sku: _s, ...k }) => k), links: p.links.map(({ target_id, kind }) => ({ target_id, kind })) };
    const r = await run(() => api<P>(fresh ? "POST" : "PUT", `/admin/products${fresh ? "" : `/${p.id}`}`, { body }));
    if (!r) return;
    setDirty(false); toast.success(body.status === "active" ? "Saved. It is on sale." : "Saved");
    if (fresh) router.replace(`/admin/products/${r.id}`); else { setP(r); onSaved?.(r); }
  };
  const sections = SECTIONS.filter(([k]) => (k === "kit" ? p.kind === "kit" : k !== "match" || p.kind === "simple"));
  return (
    <form method="post" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
      <Page back={{ href: "/admin/products", name: "Products" }} title={<span className="flex flex-wrap items-center gap-3">{p.name || "New product"}<Status v={p.status} label={p.status === "active" ? "On sale" : undefined} />{p.is_demo && <Badge>Sample data</Badge>}</span>}
        actions={<>{!fresh && <><Button variant="outline" asChild><a href={`/products/${p.slug}`} target="_blank" rel="noreferrer">View in store</a></Button><Button variant="outline" onClick={() => save(`/admin/products/${p.id}/label.pdf`, "labels.pdf")}><Barcode className="size-4" aria-hidden />Labels</Button></>}<Button type="submit" variant={p.status === "active" ? "primary" : "outline"} busy={busy}>Save</Button>{p.status !== "active" && <Button busy={busy} onClick={() => submit("active")}>Save and put on sale</Button>}</>}>
        {error && <Notice tone="bad" className="mb-4">{error.message}</Notice>}
        <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[180px_1fr]">
          <nav aria-label="Sections" className="no-bar sticky top-16 z-20 -mx-4 flex gap-1 overflow-x-auto bg-surface px-4 py-2 lg:top-20 lg:mx-0 lg:block lg:px-0">{sections.map(([k, n]) => <a key={k} href={`#${k}`} className="flex min-h-9 items-center whitespace-nowrap rounded-md px-3 text-[length:var(--body)] text-muted hover:bg-tile hover:text-ink">{n}</a>)}</nav>
          <div className="min-w-0 space-y-4">
            <Panel id="basics" title="Basics"><div className="grid grid-cols-1 gap-4 sm:grid-cols-2">{text("name", "Product name", { required: true, wrap: "sm:col-span-2", maxLength: 200 })}
              <Select label="Category" required value={String(p.category_id)} onChange={(e) => set("category_id", Number(e.target.value))} error={errorFor("category_id")}><option value="" disabled>Choose a category</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}</Select>
              <Select label="Brand" value={String(p.brand_id ?? "")} onChange={(e) => set("brand_id", e.target.value ? Number(e.target.value) : null)}><option value="">No brand</option>{brands.map((b) => <option key={b.id} value={b.id}>{b.label}</option>)}</Select>
              <Select label="Type" required value={p.kind} onChange={(e) => set("kind", e.target.value)} hint={p.kind === "kit" ? "A kit is sold from the stock of its parts." : undefined}><option value="simple">Single product</option><option value="kit">Kit made of other products</option></Select>{text("model_number", "Model number")}
              <Textarea label="Short description" wrap="sm:col-span-2" rows={2} maxLength={400} value={String(p.short_description ?? "")} onChange={(e) => set("short_description", e.target.value)} hint="One or two sentences. Shown beside the price and on cards." />
              {start.is_demo && <Check className="sm:col-span-2" label="This is a sample product" checked={p.is_demo !== false} onChange={(e) => set("is_demo", e.target.checked)} hint="Take the tick away when the price, the photos and the details are your own. Samples leave the store when you remove the sample products." />}</div></Panel>
            <Photos images={p.images} name={p.name} sku={p.variants[0]?.sku} set={(v) => set("images", v)} />
            <Panel id="price" title="Price and SKU" action={<Button size="sm" variant="outline" onClick={() => set("variants", [...p.variants, { ...variant(), price: p.variants[0]?.price ?? "" }])}><Plus className="size-4" aria-hidden />Add an option</Button>}>
              <p className="mb-4 text-sm text-muted">Prices include GST. Add options only when the same product comes in sizes, values or pack counts.</p>
              <div className="space-y-4">{p.variants.map((v, i) => <VariantRow key={v.id ?? `n${i}`} v={v} many={p.variants.length > 1} kit={p.kind === "kit"} costs={can("costs.view")} set={(x) => set("variants", p.variants.map((o, n) => (n === i ? x : o)))} remove={() => set("variants", p.variants.filter((_, n) => n !== i))} />)}</div></Panel>
            {p.kind === "kit" && <Panel id="kit" title="Kit parts">
              <ul className="mb-4 divide-y">{p.kit_items.map((k, i) => { const up = (x: Partial<KitRow>) => set("kit_items", p.kit_items.map((o, n) => (n === i ? { ...o, ...x } : o))); return <li key={k.variant_id} className="grid grid-cols-1 items-end gap-3 py-3 sm:grid-cols-[1fr_80px_1fr_auto_auto]"><span className="self-center"><span className="block font-medium">{k.name}</span><span className="font-mono text-xs text-muted">{k.sku}</span></span><Input label="Quantity" required type="number" min={1} value={k.qty} onChange={(e) => up({ qty: Number(e.target.value) || 1, max_qty: Math.max(k.max_qty, Number(e.target.value) || 1) })} /><Input label="Note" value={k.note} onChange={(e) => up({ note: e.target.value })} /><Check label="Optional" className="self-center" checked={k.is_optional} onChange={(e) => up({ is_optional: e.target.checked })} /><RemoveButton label={`Remove ${k.name}`} onClick={() => set("kit_items", p.kit_items.filter((_, n) => n !== i))} /></li>; })}</ul>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-[1fr_200px]"><VariantPicker label="Add a part" onPick={(v) => { if (!p.kit_items.some((k) => k.variant_id === v.id)) set("kit_items", [...p.kit_items, { variant_id: v.id, name: v.name, sku: v.sku, qty: 1, is_optional: false, max_qty: 10, alternatives: [], note: "" }]); }} />{text("kit_discount_pct", "Kit discount (%)", { type: "number", min: 0, max: 90, step: "0.5" })}</div></Panel>}
            <Panel id="details" title="Description" className="space-y-5"><RichText label="Full description" value={p.description} onChange={(v) => set("description", v)} /><div className="grid grid-cols-1 gap-4 sm:grid-cols-2"><ListField label="What is in the box" value={p.package_contents} set={(v) => set("package_contents", v)} /><Textarea label="Works with" rows={3} value={String(p.compatibility ?? "")} onChange={(e) => set("compatibility", e.target.value)} />{text("warranty", "Warranty")}{text("video_url", "Video link", { type: "url", placeholder: "https://" })}{text("country_of_origin", "Country of origin", { hint: "Needed on every product. Shoppers can filter by it." })}{text("net_quantity", "Net quantity", { hint: "Such as 1 piece or 5 m." })}{text("manufacturer", "Manufacturer", { hint: "Name and address." })}{text("importer", "Importer", { hint: "Name and address, if the product is imported." })}</div></Panel>
            <Panel id="specs" title="Specifications"><div className="grid grid-cols-1 gap-4 sm:grid-cols-3">{text("voltage", "Voltage")}{text("current", "Current")}{text("power_rating", "Power")}{text("dimensions", "Size")}{text("weight", "Weight")}{text("material", "Material")}</div>
              <h3 className="mb-3 mt-6 text-[length:var(--body)]">More fields, used by the store filters</h3><div className="space-y-2">{Object.entries(p.specs).map(([k, v]) => { const d = specs.data?.items.find((x) => x.key === k); return <div key={k} className="flex items-center gap-3"><span className="w-44 shrink-0 text-[length:var(--body)]">{d?.label ?? titleCase(k)}{d?.unit && <span className="text-muted"> ({d.unit})</span>}</span><input aria-label={d?.label ?? k} value={v} onChange={(e) => set("specs", { ...p.specs, [k]: e.target.value })} className="h-10 min-w-0 flex-1 rounded-md border bg-bg px-3 outline-none focus:border-link" /><RemoveButton label={`Remove ${d?.label ?? k}`} onClick={() => set("specs", Object.fromEntries(Object.entries(p.specs).filter(([x]) => x !== k)))} /></div>; })}</div>
              <Select wrap="mt-3 max-w-sm" label="Add a specification" value="" onChange={(e) => e.target.value && set("specs", { ...p.specs, [e.target.value]: "" })}><option value="">Choose a field</option>{specs.data?.items.filter((d) => !(d.key in p.specs)).map((d) => <option key={d.key} value={d.key}>{d.group ? `${d.group}: ` : ""}{d.label}</option>)}</Select>
              <div className="mt-6"><RowsField label="Pins" keys={["pin", "use"]} value={p.pin_configuration} set={(v) => set("pin_configuration", v)} /></div></Panel>
            {p.kind === "simple" && <Electrical value={p.electrical} set={(v) => set("electrical", v)} />}
            <Files docs={p.documents} set={(v) => set("documents", v)} code={String(p.sample_code ?? "")} setCode={(v) => set("sample_code", v)} />
            <Panel id="ship" title="Delivery and tax"><div className="grid grid-cols-1 gap-4 sm:grid-cols-4"><Select label="GST rate" required wrap="sm:col-span-2" value={String(p.tax_class_id)} onChange={(e) => set("tax_class_id", Number(e.target.value))} error={errorFor("tax_class_id")}><option value="" disabled>Choose a rate</option>{taxes.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}</Select>{text("hsn_code", "HSN code", { wrap: "sm:col-span-2", inputMode: "numeric", pattern: "\\d{4}|\\d{6}|\\d{8}", hint: "4, 6 or 8 digits. Printed on the invoice." })}
              {text("ship_weight_g", "Packed weight (g)", { type: "number", min: 1, required: true })}{text("ship_length_cm", "Length (cm)", { type: "number", step: "0.1", min: 0.1, required: true })}{text("ship_width_cm", "Width (cm)", { type: "number", step: "0.1", min: 0.1, required: true })}{text("ship_height_cm", "Height (cm)", { type: "number", step: "0.1", min: 0.1, required: true })}
              <Select label="Delivery class" required wrap="sm:col-span-2" value={String(p.shipping_class)} onChange={(e) => set("shipping_class", e.target.value)} hint="Lithium batteries travel by road only."><option value="standard">Standard</option><option value="lithium">Contains a lithium battery</option><option value="hazardous">Hazardous</option></Select></div></Panel>
            <Panel id="show" title="Where it appears" className="space-y-5"><ListField label="Tags" value={p.tags} set={(v) => set("tags", v)} />{groups.length > 0 && <fieldset><legend className="mb-1.5 text-sm font-semibold">Collections</legend><div className="grid grid-cols-1 sm:grid-cols-3">{groups.map((g) => <Check key={g.id} label={g.label} checked={p.collections.includes(g.id)} onChange={(e) => set("collections", e.target.checked ? [...p.collections, g.id] : p.collections.filter((x) => x !== g.id))} />)}</div></fieldset>}
              <fieldset><legend className="mb-1.5 text-sm font-semibold">Linked products</legend><ul className="mb-3 divide-y">{p.links.map((l, i) => <li key={`${l.target_id}${l.kind}`} className="flex items-center gap-3 py-2"><span className="flex-1">{l.name ?? `Product ${l.target_id}`}</span><Select label="How it is linked" hideLabel value={l.kind} onChange={(e) => set("links", p.links.map((x, n) => (n === i ? { ...x, kind: e.target.value } : x)))}><option value="related">Related</option><option value="accessory">Accessory</option><option value="bundle">Bought together</option><option value="replacement">Replacement</option></Select><RemoveButton label={`Remove ${l.name}`} onClick={() => set("links", p.links.filter((_, n) => n !== i))} /></li>)}</ul><ProductAdd onPick={(id, name) => { if (id !== p.id && !p.links.some((l) => l.target_id === id)) set("links", [...p.links, { target_id: id, kind: "related", name }]); }} /></fieldset></Panel>
            <Panel id="search" title="Search engines"><div className="space-y-4">{text("slug", "Web address", { hint: "Leave empty and we make one from the name. Old addresses keep working only while you do not change this.", className: "font-mono text-sm" })}{text("seo_title", "Title", { maxLength: 120, placeholder: p.name })}<Textarea label="Description" rows={2} maxLength={300} value={String(p.seo_description ?? "")} onChange={(e) => set("seo_description", e.target.value)} placeholder={String(p.short_description ?? "")} /></div></Panel>
            {!fresh && p.status !== "archived" && <Confirm variant="danger" danger label={<><Trash2 className="size-4" aria-hidden />Take off sale</>} title={`Take “${p.name}” off sale?`} yes="Take off sale" onYes={async () => { await api("DELETE", `/admin/products/${p.id}`); toast.success("Archived"); router.replace("/admin/products"); }}>It leaves the store but stays on old orders and invoices. You can put it back on sale any time.</Confirm>}
          </div>
        </div>
        {dirty && <div className="sticky bottom-0 z-20 -mx-4 mt-5 flex items-center justify-end gap-3 border-t bg-bg px-4 py-3 sm:-mx-6 sm:px-6"><span className="mr-auto text-sm text-muted" role="status">You have unsaved changes</span><Button variant="outline" onClick={() => { setP(start); setDirty(false); }}>Discard</Button><Button type="submit" busy={busy}>Save</Button></div>}
      </Page>
    </form>
  );
}
const ProductAdd = ({ onPick }: { onPick: (id: number, name: string) => void }) => <VariantPicker label="Link a product" onPick={(v) => onPick(v.product_id, v.name)} />;

function VariantRow({ v, set, remove, many, kit, costs }: { v: V; set: (v: V) => void; remove: () => void; many: boolean; kit: boolean; costs: boolean }) {
  const [more, setMore] = useState(false), f = (k: keyof V, label: string, o: Partial<React.ComponentProps<typeof Input>> = {}) => <Input label={label} value={(v[k] as string | number | null) ?? ""} onChange={(e) => set({ ...v, [k]: e.target.value })} {...o} />, money = { type: "number", step: "0.01", min: 0, inputMode: "decimal" as const };
  const opts = Object.entries(v.options).map(([a, b]) => `${a}: ${b}`).join(", ");
  return (
    <div className={cn(many && "rounded-md border p-4")}>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">{many && <><Input label="Option name" required value={v.title} onChange={(e) => set({ ...v, title: e.target.value })} placeholder="Pack of 10" wrap="sm:col-span-2" /><Input label="Choices" wrap="sm:col-span-2" defaultValue={opts} placeholder="Size: 10 mm, Colour: Red" onBlur={(e) => set({ ...v, options: Object.fromEntries(e.target.value.split(",").map((x) => x.split(":").map((y) => y.trim())).filter((x) => x[0] && x[1])) })} hint="Shoppers pick from these." /></>}
        {f("sku", "SKU", { required: true, className: "font-mono text-sm" })}{f("price", "Price", { required: true, ...money })}{f("sale_price", "Sale price", money)}{costs ? f("cost_price", "Cost price", { ...money, hint: "Only staff with cost access see this." }) : <span />}</div>
      <div className="mt-3 flex flex-wrap items-center gap-4">{v.stock !== undefined && !kit && <span className="num text-sm text-muted">{v.stock} in stock. <Link className="link" href={`/admin/inventory?q=${encodeURIComponent(v.sku)}`}>Change stock</Link></span>}<button type="button" className="link text-sm" aria-expanded={more} onClick={() => setMore(!more)}>{more ? "Fewer settings" : "Quantity prices, limits and barcode"}</button>{many && <button type="button" onClick={remove} className="ml-auto text-sm text-bad">Remove this option</button>}</div>
      {more && <div className="mt-4 grid grid-cols-1 gap-4 border-t pt-4 sm:grid-cols-4">{f("barcode", "Barcode", { className: "font-mono text-sm" })}{f("min_qty", "Smallest order", { type: "number", min: 1, required: true })}{f("max_qty", "Largest order", { type: "number", min: 1, required: true })}{f("low_stock_threshold", "Warn at stock of", { type: "number", min: 0, required: true })}
        <fieldset className="sm:col-span-3"><legend className="mb-1.5 text-sm font-semibold">Quantity prices</legend><div className="space-y-2">{v.tiers.map((t, i) => <div key={i} className="flex items-center gap-2 text-[length:var(--body)]"><span>From</span><input aria-label="Quantity" type="number" min={2} value={t.min_qty} onChange={(e) => set({ ...v, tiers: v.tiers.map((x, n) => (n === i ? { ...x, min_qty: e.target.value } : x)) })} className="h-10 w-24 rounded-md border bg-bg px-3" /><span>pieces, each</span><input aria-label="Price each" type="number" step="0.01" min={0} value={t.unit_price} onChange={(e) => set({ ...v, tiers: v.tiers.map((x, n) => (n === i ? { ...x, unit_price: e.target.value } : x)) })} className="h-10 w-28 rounded-md border bg-bg px-3" /><RemoveButton label="Remove this price" onClick={() => set({ ...v, tiers: v.tiers.filter((_, n) => n !== i) })} /></div>)}<Button size="sm" variant="outline" onClick={() => set({ ...v, tiers: [...v.tiers, { min_qty: 10, unit_price: "" }] })}>Add a quantity price</Button></div></fieldset><Check label="On sale" className="self-start" checked={v.is_active} onChange={(e) => set({ ...v, is_active: e.target.checked })} /></div>}
    </div>
  );
}

function Photos({ images, set, name, sku }: { images: P["images"]; set: (v: P["images"]) => void; name: string; sku?: string }) {
  const [busy, setBusy] = useState(0), [drag, setDrag] = useState<number | null>(null), file = useRef<HTMLInputElement>(null), latest = useRef(images);
  useEffect(() => { latest.current = images; }, [images]);
  const add = async (files: File[]) => { setBusy(files.length); for (const f of files) { try { const url = await uploadImage(f); latest.current = [...latest.current, { url, alt: name }]; set(latest.current); } catch (e) { toast.error(message(e)); } setBusy((n) => n - 1); } };
  const move = (a: number, b: number) => { if (b < 0 || b >= images.length || a === b) return; const x = [...images]; x.splice(b, 0, ...x.splice(a, 1)); set(x); };
  return (
    <Panel id="photos" title="Photos" action={<CopyButton text={CLEAN} label="Copy the clean-up prompt" />}>
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); if (e.dataTransfer.files.length) void add([...e.dataTransfer.files]); }}>
        {images.map((im, i) => <li key={im.url} draggable onDragStart={() => setDrag(i)} onDragOver={(e) => { e.preventDefault(); if (drag !== null && drag !== i) { move(drag, i); setDrag(i); } }} onDragEnd={() => setDrag(null)} className={cn("rounded-md border", drag === i && "opacity-50")}><div className="relative aspect-square overflow-hidden rounded-t-md bg-white"><Image src={im.url} alt={im.alt} fill sizes="220px" className="object-contain" /><GripVertical className="absolute left-1.5 top-1.5 size-5 cursor-grab text-[#566072]" aria-hidden />{i === 0 && <span className="absolute bottom-1.5 left-1.5"><Badge>Main photo</Badge></span>}</div>
          <input aria-label={`Describe photo ${i + 1}`} value={im.alt} onChange={(e) => set(images.map((x, n) => (n === i ? { ...x, alt: e.target.value } : x)))} placeholder="What the photo shows" className="h-9 w-full border-t bg-bg px-2 text-sm outline-none focus:bg-surface" /><div className="flex items-center border-t text-sm"><button type="button" disabled={i === 0} onClick={() => move(i, i - 1)} className="h-9 flex-1 disabled:opacity-40" aria-label={`Move photo ${i + 1} earlier`}>Earlier</button><button type="button" disabled={i === images.length - 1} onClick={() => move(i, i + 1)} className="h-9 flex-1 border-x disabled:opacity-40" aria-label={`Move photo ${i + 1} later`}>Later</button><button type="button" onClick={() => set(images.filter((_, n) => n !== i))} className="grid h-9 w-10 place-items-center hover:text-bad" aria-label={`Remove photo ${i + 1}`}><Trash2 className="size-4" /></button></div></li>)}
        <li><button type="button" disabled={busy > 0} onClick={() => file.current?.click()} className="flex aspect-square w-full flex-col items-center justify-center gap-2 rounded-md border border-dashed bg-surface p-3 text-center text-sm text-muted hover:border-ink/40">{busy ? `Uploading ${busy}` : <><Plus className="size-6" aria-hidden />Drop photos here or choose files</>}</button></li>
      </ul>
      <input ref={file} type="file" multiple accept="image/jpeg,image/png,image/webp,image/avif" className="sr-only" tabIndex={-1} aria-label="Choose photos" onChange={(e) => { void add([...(e.target.files ?? [])]); e.target.value = ""; }} />
      <p className="mt-3 text-sm text-muted">Square photos of 1600 × 1600 look best. {sku && <>You can also name files <code className="font-mono">{sku}-1.jpg</code>, <code className="font-mono">{sku}-2.jpg</code> and drop them on the <Link href="/admin/images" className="link">Pictures page</Link>.</>} Until then, shoppers see a studio picture marked as an illustration.</p>
    </Panel>
  );
}

const ROLES: [string, string][] = [["", "Not checked"], ["controller", "Controller board"], ["sensor", "Sensor"], ["module", "Module"], ["display", "Display"], ["motor", "DC motor"], ["servo", "Servo"], ["stepper", "Stepper motor"], ["motor_driver", "Motor driver"], ["battery", "Battery"], ["converter", "Voltage converter"], ["supply", "Power supply"], ["load", "Other load"]];
const FIELDS: [string, string][] = [["logic_v", "Signal voltage (V)"], ["logic_tolerant_v", "Highest signal the pins accept (V)"], ["supply_min_v", "Lowest supply (V)"], ["supply_max_v", "Highest supply (V)"], ["current_ma", "Normal current (mA)"], ["stall_ma", "Peak or stall current (mA)"], ["out_v", "Output voltage (V)"], ["out_ma", "Output current (mA)"], ["drive_min_v", "Lowest motor voltage (V)"], ["drive_max_v", "Highest motor voltage (V)"], ["drive_ma", "Motor current per channel (mA)"]];
function Electrical({ value, set }: { value: Record<string, unknown>; set: (v: Record<string, unknown>) => void }) {
  return <Panel id="match" title="Compatibility check"><p className="mb-4 max-w-2xl text-sm text-muted">The Project Builder uses these numbers to warn shoppers about voltage and current problems. Copy them from the datasheet, and leave out anything you are not sure of. The store then says it is unknown.</p><div className="grid grid-cols-1 gap-4 sm:grid-cols-3"><Select label="What it does in a build" value={String(value.role ?? "")} onChange={(e) => { const { role: _r, ...rest } = value; set(e.target.value ? { ...rest, role: e.target.value } : rest); }}>{ROLES.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</Select>
    {FIELDS.map(([k, n]) => <Input key={k} label={n} type="number" step="any" min={0} value={value[k] === undefined || value[k] === null ? "" : String(value[k])} onChange={(e) => { const { [k]: _old, ...rest } = value; set(e.target.value === "" ? rest : { ...rest, [k]: Number(e.target.value) }); }} />)}<Check label="Works with 5 V boards" className="self-end pb-2" checked={!!value.accepts_5v} onChange={(e) => { const { accepts_5v: _a, ...rest } = value; set(e.target.checked ? { ...rest, accepts_5v: true } : rest); }} /></div></Panel>;
}
function Files({ docs, set, code, setCode }: { docs: P["documents"]; set: (v: P["documents"]) => void; code: string; setCode: (v: string) => void }) {
  const file = useRef<HTMLInputElement>(null), [busy, setBusy] = useState(false);
  return <Panel id="files" title="Files and code" action={<Button size="sm" variant="outline" busy={busy} onClick={() => file.current?.click()}><FileUp className="size-4" aria-hidden />Upload a PDF</Button>}>
    <div className="space-y-2">{docs.map((d, i) => { const up = (x: Partial<(typeof docs)[number]>) => set(docs.map((o, n) => (n === i ? { ...o, ...x } : o))); return <div key={i} className="grid grid-cols-1 items-center gap-2 sm:grid-cols-[150px_1fr_1.3fr_auto]"><Select label="Type" hideLabel value={d.kind} onChange={(e) => up({ kind: e.target.value })}>{["datasheet", "manual", "circuit", "code", "other"].map((k) => <option key={k} value={k}>{titleCase(k)}</option>)}</Select><Input label="File name" hideLabel required placeholder="Name shown to shoppers" value={d.title} onChange={(e) => up({ title: e.target.value })} /><Input label="Link" hideLabel required placeholder="https:// or an uploaded file" value={d.url} onChange={(e) => up({ url: e.target.value })} /><RemoveButton label={`Remove ${d.title}`} onClick={() => set(docs.filter((_, n) => n !== i))} /></div>; })}<Button size="sm" variant="outline" onClick={() => set([...docs, { kind: "datasheet", title: "", url: "" }])}>Add a link</Button></div>
    <input ref={file} type="file" accept="application/pdf" className="sr-only" tabIndex={-1} aria-label="Choose a PDF" onChange={async (e) => { const f = e.target.files?.[0]; e.target.value = ""; if (!f) return; setBusy(true); try { const form = new FormData(); form.append("file", f); const r = await api<{ url: string }>("POST", "/admin/uploads/pdf", { form }); set([...docs, { kind: "datasheet", title: f.name.replace(/\.pdf$/i, ""), url: r.url }]); } catch (x) { toast.error(message(x)); } setBusy(false); }} />
    <Textarea wrap="mt-5" label="Example code" rows={8} className="font-mono text-[13px]" spellCheck={false} value={code} onChange={(e) => setCode(e.target.value)} /></Panel>;
}

type Dry = { applied: boolean; rows: number; created: number; changes: { sku: string; field: string; from: string | number; to: string | number }[]; change_count: number; errors: { row: number; sku: string; message: string }[]; hints: string[] };
export function ImportProducts() {
  const [file, setFile] = useState<File | null>(null), [house, setHouse] = useState(""), [cat, setCat] = useState(""), [d, setD] = useState<Dry | null>(null), { busy, run } = useAction(), houses = useRefs("warehouses"), cats = useRefs("categories");
  const send = (f: File, apply: boolean) => run(async () => { const form = new FormData(); form.append("file", f); const r = await api<Dry>("POST", `/admin/products/import?apply=${apply}${house ? `&warehouse_id=${house}` : ""}`, { form }); setD(r); if (r.applied) toast.success(`${plural(r.change_count, "change")} saved`); return r; });
  const get = (filled: boolean) => run(() => download(`/admin/products/sheet?filled=${filled}${filled && cat ? `&category_id=${cat}` : ""}`, filled ? "products.xlsx" : "product-form.xlsx"));
  return (
    <Page back={{ href: "/admin/products", name: "Products" }} title="Import from Excel" sub="Change prices, stock and names of many products at once, or add new ones. You see every change before anything is saved.">
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[1fr_340px]">
        <div className="space-y-4">
          <Panel title="1. Get the Excel file">
            <div className="grid grid-cols-1 gap-x-6 gap-y-5 sm:grid-cols-2">
              <div><h3 className="font-semibold">For new products</h3><p className="mb-3 mt-1 text-[length:var(--body)] text-muted">An empty form with lists to choose from, an example and help for every column.</p><Button variant="outline" busy={busy} onClick={() => get(false)}><FileDown className="size-4" aria-hidden />Download the empty form</Button></div>
              <div><h3 className="font-semibold">For products you have</h3><p className="mb-3 mt-1 text-[length:var(--body)] text-muted">All your products with their present prices, stock and details. Change what you want.</p><div className="flex flex-wrap gap-2"><Select label="Which products" hideLabel wrap="min-w-44 flex-1" value={cat} onChange={(e) => setCat(e.target.value)}><option value="">All categories</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}</Select><Button variant="outline" busy={busy} onClick={() => get(true)}><FileDown className="size-4" aria-hidden />Download my products</Button></div></div>
            </div>
          </Panel>
          <Panel title="2. Choose the filled file"><div className="grid grid-cols-1 gap-4 sm:grid-cols-2"><Input label="CSV or Excel file" required type="file" accept=".csv,.xlsx" className="py-2" onChange={(e) => { const f = e.target.files?.[0] ?? null; setFile(f); setD(null); if (f) void send(f, false); }} /><Select label="Warehouse for the stock column" value={house} onChange={(e) => setHouse(e.target.value)}><option value="">Default warehouse</option>{houses.map((h) => <option key={h.id} value={h.id}>{h.label}</option>)}</Select></div></Panel>
          {busy && !d && <Skeleton className="h-40" />}
          {d && <Panel title={d.applied ? "Done" : "3. Check the changes"} action={!d.applied && <Button busy={busy} disabled={d.errors.length > 0 || d.change_count === 0} onClick={() => file && send(file, true)}>Save {plural(d.change_count, "change")}</Button>}>
            <p className="num mb-3">{plural(d.rows, "row")} read, {plural(d.created, "new product")}, {plural(d.change_count, "change")}.{d.created > 0 && " New products start as drafts."}</p>
            {d.errors.length > 0 && <Notice tone="bad" className="mb-4"><b className="font-semibold">Fix these rows in the file, then choose it again.</b><ul className="mt-1">{d.errors.map((e) => <li key={e.row}>Row {e.row}, <span className="font-mono text-sm">{e.sku}</span>: {e.message}</li>)}</ul></Notice>}
            {d.hints.map((h) => <Notice key={h} tone="warn" className="mb-4">{h}</Notice>)}
            {d.changes.length > 0 && <Table rows={d.changes} cols={[{ head: "SKU", cell: (c) => <span className="font-mono text-sm">{c.sku}</span> }, { head: "Field", cell: (c) => titleCase(c.field) }, { head: "Now", cell: (c) => <span className="text-muted">{String(c.from) || "Empty"}</span> }, { head: "Changes to", wide: true, cell: (c) => <b className="font-medium">{String(c.to)}</b> }]} />}
          </Panel>}
        </div>
        <Panel title="Good to know"><ul className="list-disc space-y-2.5 pl-4 text-[length:var(--body)] text-muted">{["The store finds a product by its SKU. A SKU it does not know becomes a new product, hidden until you make it active.", "A new product needs a SKU, name, category, price and GST rate. These columns are dark blue.", "Brown columns hold what the law asks for: origin, manufacturer, importer, net quantity and HSN code.", "An empty cell changes nothing. Type clear to empty a field.", "If one row has a mistake, nothing is saved, and you see which row to fix.", "Photos are not in the file. Name them after the SKU, such as SKU-1.jpg, and drop them all on Pictures."].map((t) => <li key={t}>{t}</li>)}</ul></Panel>
      </div>
    </Page>
  );
}

