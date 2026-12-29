import type { Metadata } from "next";
import { WishlistView } from "@/components/shop/wishlist-view";
import { Crumbs, Heading } from "@/components/ui/bits";

export const metadata: Metadata = { title: "Wishlist", robots: { index: false } };
export default function Page() { return <div className="wrap pb-10"><Crumbs items={[{ name: "Wishlist" }]} /><Heading as="h1" title="Wishlist" /><WishlistView /></div>; }
