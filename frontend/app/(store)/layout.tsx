import { cookies, headers } from "next/headers";
import { Suspense } from "react";
import { CartSheet } from "@/components/shop/cart-sheet";
import { Analytics, CompareBar } from "@/components/shop/extras";
import { Footer } from "@/components/shop/footer";
import { Genie } from "@/components/shop/genie";
import { NavProgress } from "@/components/shop/nav-progress";
import { Header, TabBar } from "@/components/shop/header";
import { ShopProvider } from "@/components/shop/provider";
import { MotionRoot } from "@/components/ui/motion";
import { getStore, SITE } from "@/lib/server";
import { jsonLd } from "@/lib/format";

export default async function StoreLayout({ children }: { children: React.ReactNode }) {
  const [store, h, c] = await Promise.all([getStore(), headers(), cookies()]);
  const nonce = h.get("x-nonce") ?? undefined, want = c.get("lang")?.value ?? "en", lang = store.localisation.languages.includes(want) ? want : "en";
  const org = {
    "@context": "https://schema.org", "@type": "OnlineStore", name: store.branding.name, legalName: store.seller.legal_name, url: SITE, email: store.contact.email, telephone: store.contact.phone, address: store.seller.address,
    ...(store.branding.logo_url ? { logo: new URL(store.branding.logo_url, SITE).href } : {}), sameAs: Object.values(store.social).filter((x) => x.startsWith("https://")),
  };
  return (
    <MotionRoot><ShopProvider store={store} lang={lang}>
      <script nonce={nonce} suppressHydrationWarning type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd(org) }} />
      <Suspense fallback={null}><NavProgress /></Suspense>
      <Header />
      {store.demo.is_demo_catalogue && <p className="bg-warn-bg py-2 text-center text-sm font-medium text-warn"><span className="wrap block">Preview store. Products, prices and stock are samples, so please do not order yet.</span></p>}
      <main id="main" tabIndex={-1} className="min-h-[60dvh] outline-none">{children}</main>
      <Footer />
      <CompareBar /><TabBar /><CartSheet /><Genie /><Analytics nonce={nonce} />
    </ShopProvider></MotionRoot>
  );
}
