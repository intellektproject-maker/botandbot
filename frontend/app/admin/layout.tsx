import type { Metadata } from "next";
import { Suspense } from "react";
import { AdminShell } from "@/components/admin/shell";
import { ShopProvider } from "@/components/shop/provider";
import { getStore } from "@/lib/server";

export const metadata: Metadata = { title: "Store admin", robots: { index: false, follow: false } };

export default async function AdminLayout({ children }: { children: React.ReactNode }) {
  return <ShopProvider store={await getStore()} lang="en"><AdminShell><Suspense>{children}</Suspense></AdminShell></ShopProvider>;
}
