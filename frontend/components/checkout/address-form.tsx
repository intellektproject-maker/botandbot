"use client";
import { useEffect, useState } from "react";
import { useShop } from "@/components/shop/provider";
import { Input, Select } from "@/components/ui/field";
import { api } from "@/lib/api";
import type { Address, Delivery } from "@/lib/types";

export const blank: Address = { name: "", phone: "", line1: "", line2: "", city: "", state_code: "", pincode: "" };
export const local = (p: string) => p.replace(/^\+91/, "");
export const complete = (a: Address) => a.name.trim().length > 1 && /^(\+?91|0)?[6-9]\d{9}$/.test(a.phone.replace(/[\s-]/g, "")) && a.line1.trim().length > 2 && a.city.trim().length > 1 && !!a.state_code && /^[1-9]\d{5}$/.test(a.pincode);

/** The PIN code comes first, because it fills in the state. */
export function AddressFields({ value, onChange, errorFor, group = "shipping" }: { value: Address; onChange: (next: (a: Address) => Address) => void; errorFor: (f: string) => string | null; group?: "shipping" | "billing" }) {
  const { store } = useShop(), [hint, setHint] = useState("");
  // Each change is worked out from the newest address. Otherwise a key pressed in the moment when the state arrives would wipe the state again.
  const change = (part: Partial<Address>) => onChange((a) => ({ ...a, ...part }));
  const set = (k: keyof Address) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => change({ [k]: e.target.value });
  const err = (f: string) => errorFor(`${group}_address.${f}`) ?? errorFor(f);
  useEffect(() => {
    if (!/^[1-9]\d{5}$/.test(value.pincode)) return;
    const c = new AbortController();
    api<Delivery>("POST", "/shipping/check", { body: { pincode: value.pincode }, signal: c.signal }).then((r) => {
      setHint("");
      const code = r.states?.length === 1 ? store.states.find((s) => s.name === r.states![0])?.code : undefined;
      if (code) change({ state_code: code });
    }).catch((e) => { if (e.name !== "AbortError" && e.code === "bad_pincode") setHint(e.message); });
    return () => c.abort();
  }, [value.pincode]); // eslint-disable-line react-hooks/exhaustive-deps
  const ac = (x: string) => `${group} ${x}`;
  return (
    <div className="grid gap-4 sm:grid-cols-6">
      <Input wrap="sm:col-span-3" label="Full name" required autoComplete={ac("name")} value={value.name} onChange={set("name")} maxLength={120} error={err("name")} />
      <Input wrap="sm:col-span-3" label="Mobile number" required type="tel" inputMode="tel" autoComplete={ac("tel-national")} value={value.phone} onChange={set("phone")} maxLength={16} error={err("phone")} placeholder="10 digits" />
      <Input wrap="sm:col-span-2" label="PIN code" required inputMode="numeric" autoComplete={ac("postal-code")} value={value.pincode} onChange={(e) => change({ pincode: e.target.value.replace(/\D/g, "").slice(0, 6) })} error={hint || err("pincode")} />
      <Input wrap="sm:col-span-2" label="Town or city" required autoComplete={ac("address-level2")} value={value.city} onChange={set("city")} maxLength={80} error={err("city")} />
      <Select wrap="sm:col-span-2" label="State" required autoComplete={ac("address-level1")} value={value.state_code} onChange={set("state_code")} error={err("state_code")}><option value="">Choose</option>{store.states.map((s) => <option key={s.code} value={s.code}>{s.name}</option>)}</Select>
      <Input wrap="sm:col-span-6" label="House, building and street" required autoComplete={ac("address-line1")} value={value.line1} onChange={set("line1")} maxLength={200} error={err("line1")} />
      <Input wrap="sm:col-span-6" label="Area or landmark" autoComplete={ac("address-line2")} value={value.line2} onChange={set("line2")} maxLength={200} error={err("line2")} />
    </div>
  );
}

export function AddressLines({ a, className }: { a: Address; className?: string }) {
  const { store } = useShop();
  return <address className={className ?? "not-italic"}><b>{a.name}</b><br />{a.line1}{a.line2 && <>, {a.line2}</>}<br />{a.city}, {store.states.find((s) => s.code === a.state_code)?.name} {a.pincode}<br /><span className="num">{a.phone}</span></address>;
}
