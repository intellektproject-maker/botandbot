"use client";
import { useState } from "react";
import { AddressFields, AddressLines, blank, complete, local } from "@/components/checkout/address-form";
import { useAction } from "@/components/shop/provider";
import { Badge, Empty, Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Check, Select } from "@/components/ui/field";
import { Overlay } from "@/components/ui/overlay";
import { api } from "@/lib/api";
import type { Address } from "@/lib/types";
import { Load, Title } from "./load";
import { useLoad } from "./use-load";

export function Addresses() {
  const q = useLoad<Address[]>("/addresses"), { run } = useAction(), [edit, setEdit] = useState<Address | null>(null);
  return (
    <>
      <Title action={<Button onClick={() => setEdit({ ...blank, label: "Home" })}>Add address</Button>}>Addresses</Title>
      <Load q={q}>{(d) => d.length ? <ul className="grid gap-4 sm:grid-cols-2">{d.map((a) => <li key={a.id} className="rounded-lg border p-5"><p className="mb-2 flex gap-2"><Badge>{a.label}</Badge>{a.is_default && <Badge tone="ok">Default</Badge>}</p><AddressLines a={a} /><div className="mt-3 flex gap-5"><button type="button" className="link min-h-9" onClick={() => setEdit({ ...a, phone: local(a.phone) })}>Edit<span className="sr-only"> {a.label} address</span></button><button type="button" className="min-h-9 font-semibold text-muted hover:text-bad" onClick={async () => { await run(() => api("DELETE", `/addresses/${a.id}`)); q.reload(); }}>Delete<span className="sr-only"> {a.label} address</span></button></div></li>)}</ul> : <Empty title="No saved addresses">Save one to check out faster.</Empty>}</Load>
      <Overlay open={!!edit} onOpenChange={() => setEdit(null)} title={edit?.id ? "Edit address" : "New address"} side="right">{edit && <Form a={edit} done={() => { setEdit(null); q.reload(); }} />}</Overlay>
    </>
  );
}
function Form({ a, done }: { a: Address; done: () => void }) {
  const [v, setV] = useState(a), { busy, run, error, errorFor } = useAction();
  return <form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const { id, ...body } = v; if (await run(() => api(id ? "PUT" : "POST", id ? `/addresses/${id}` : "/addresses", { body }), { quiet: true })) done(); }}><Select label="Label" required value={v.label} onChange={(e) => setV((a) => ({ ...a, label: e.target.value }))}>{["Home", "Work", "College", "Lab", "Other"].map((x) => <option key={x}>{x}</option>)}</Select><AddressFields value={v} onChange={setV} errorFor={errorFor} /><Check label="Use as my default address" checked={!!v.is_default} onChange={(e) => setV((a) => ({ ...a, is_default: e.target.checked }))} />{error && !error.field && <Notice tone="bad">{error.message}</Notice>}<Button type="submit" block busy={busy} disabled={!complete(v)}>Save address</Button></form>;
}
