import { Clock3, Mail, MapPin, MessageCircle, Phone } from "lucide-react";
import Link from "next/link";
import { getStore } from "@/lib/server";

export async function ContactLines() {
  const { contact: c, seller: s } = await getStore(), digits = (x: string) => x.replace(/[^\d+]/g, ""), row = "flex gap-3.5";
  return (
    <section aria-label="Contact details" className="h-fit space-y-5 rounded-lg bg-navy p-7 text-white">
      {c.phone && <p className={row}><Phone className="mt-0.5 size-5 shrink-0 text-accent" aria-hidden /><span><a href={`tel:${digits(c.phone)}`} className="block min-h-[24px] leading-6 font-semibold hover:underline">{c.phone}</a>{c.phone_alt && <a href={`tel:${digits(c.phone_alt)}`} className="block min-h-[24px] leading-6 font-semibold hover:underline">{c.phone_alt}</a>}</span></p>}
      {c.whatsapp && <p className={row}><MessageCircle className="mt-0.5 size-5 shrink-0 text-accent" aria-hidden /><a href={`https://wa.me/${digits(c.whatsapp).replace("+", "")}`} target="_blank" rel="noreferrer" className="font-semibold hover:underline">Chat on WhatsApp</a></p>}
      {c.email && <p className={row}><Mail className="mt-0.5 size-5 shrink-0 text-accent" aria-hidden /><a href={`mailto:${c.email}`} className="break-all font-semibold hover:underline">{c.email}</a></p>}
      {c.hours && <p className={row}><Clock3 className="mt-0.5 size-5 shrink-0 text-accent" aria-hidden /><span>{c.hours}</span></p>}
      {c.address && <p className={row}><MapPin className="mt-0.5 size-5 shrink-0 text-accent" aria-hidden /><span>{s.legal_name && <b className="block">{s.legal_name}</b>}{c.address}</span></p>}
      {s.grievance_officer && <p className="border-t border-white/20 pt-4 text-[length:var(--body)]">{s.grievance_title}: <b>{s.grievance_officer}</b>{s.grievance_contact && `, ${s.grievance_contact}`}. <Link href="/grievance-redressal" className="underline">How to complain</Link></p>}
    </section>
  );
}
