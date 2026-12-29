import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import { cookies, headers } from "next/headers";
import { Toaster } from "sonner";
import { getStore, SITE } from "@/lib/server";
import "./globals.css";

// Made by scripts/fonts.py. The rupee and ohm signs are in small files of their own, in globals.css.
const inter = localFont({ src: "./fonts/inter.woff2", weight: "400 700", variable: "--f-inter", display: "swap" });
const archivo = localFont({ src: "./fonts/archivo.woff2", weight: "500 750", variable: "--f-archivo", display: "swap" });
const mono = localFont({ src: "./fonts/mono.woff2", weight: "400 600", variable: "--f-mono", display: "swap", preload: false });

export async function generateMetadata(): Promise<Metadata> {
  const s = await getStore();
  const title = `${s.branding.name}: robotics kits, sensors and electronics in India`;
  return {
    metadataBase: new URL(SITE), title: { default: title, template: `%s | ${s.branding.name}` }, description: s.seo.default_description, applicationName: s.branding.name,
    openGraph: { type: "website", locale: "en_IN", siteName: s.branding.name, title, description: s.seo.default_description }, twitter: { card: "summary_large_image" },
    icons: { icon: s.branding.favicon_url || "/icon.svg" }, verification: { google: s.seo.google_site_verification || undefined }, formatDetection: { telephone: false },
  };
}
export const viewport: Viewport = { themeColor: [{ media: "(prefers-color-scheme: light)", color: "#ffffff" }, { media: "(prefers-color-scheme: dark)", color: "#0a0f18" }], width: "device-width", initialScale: 1, viewportFit: "cover" };

const hex = (v: string, fallback: string) => (/^#[0-9a-f]{6}$/i.test(v) ? v : fallback);

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const [s, h, c] = await Promise.all([getStore(), headers(), cookies()]);
  const lang = c.get("lang")?.value ?? "en", nonce = h.get("x-nonce") ?? undefined, b = s.branding;
  const vars = { "--brand": hex(b.color_primary, "#1452f0"), "--navy": hex(b.color_ink, "#0b1424"), "--accent": hex(b.color_accent, "#0fa3c4") } as React.CSSProperties;
  return (
    <html lang={s.localisation.languages.includes(lang) ? lang : "en"} style={vars} className={`${inter.variable} ${archivo.variable} ${mono.variable}`} suppressHydrationWarning>
      <head>
        {/* Applies the saved theme before the first paint, so the page does not flash. */}
        <script nonce={nonce} suppressHydrationWarning dangerouslySetInnerHTML={{ __html: `try{var t=localStorage.getItem("theme");if(t==="dark"||(!t&&matchMedia("(prefers-color-scheme: dark)").matches))document.documentElement.classList.add("dark")}catch(e){}` }} />
      </head>
      <body>
        {children}
        <Toaster position="bottom-center" richColors closeButton offset={24} mobileOffset={{ bottom: 84 }} />
      </body>
    </html>
  );
}
