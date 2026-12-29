import type { MetadataRoute } from "next";
import { SITE } from "@/lib/server";

export const dynamic = "force-dynamic";
export default function robots(): MetadataRoute.Robots {
  if (process.env.ALLOW_INDEXING !== "true") return { rules: { userAgent: "*", disallow: "/" } }; // a preview must not appear in search results
  return { rules: { userAgent: "*", allow: "/", disallow: ["/admin", "/account", "/cart", "/checkout", "/order/", "/quotations/", "/api/", "/search", "/login", "/register", "/wishlist", "/compare"] }, sitemap: `${SITE}/sitemap.xml` };
}
