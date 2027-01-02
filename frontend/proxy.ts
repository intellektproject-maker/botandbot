import { NextRequest, NextResponse } from "next/server";

const API = (process.env.API_URL || "http://localhost:8000").replace(/\/$/, "");
const REAL = process.env.CLIENT_IP_HEADER || ""; // a header that the hosting itself writes, and replaces when a client sends it
const HOPS = Number(process.env.TRUSTED_PROXY_COUNT ?? 1); // without such a header: how many of our own machines add to x-forwarded-for
const MEDIA = process.env.MEDIA_HOST ? ` https://${process.env.MEDIA_HOST}` : "";
const SITE = (process.env.SITE_URL || "").replace(/\/$/, "");
const WWW = SITE && `www.${new URL(SITE).host}`; // both names reach the store, search engines and cookies should see one
const LOCK = process.env.ORIGIN_KEY || ""; // set together with a Cloudflare rule that adds it, so nobody can walk around the firewall
const dev = process.env.NODE_ENV === "development";

/** The visitor address as our own hosting saw it, never what the client wrote. */
function visitor(req: NextRequest) {
  if (REAL) return (req.headers.get(REAL) || "").trim();
  const hops = (req.headers.get("x-forwarded-for") || "").split(",").map((x) => x.trim()).filter(Boolean);
  return hops.length >= HOPS && HOPS > 0 ? hops[hops.length - HOPS] : "";
}

export function proxy(req: NextRequest) {
  const { pathname, search } = req.nextUrl;
  if (LOCK && pathname !== "/healthz" && req.headers.get("x-origin-key") !== LOCK) return new NextResponse("Please open the store at its own address.", { status: 403, headers: { "Content-Type": "text/plain", "Cache-Control": "no-store" } });
  if (WWW && req.headers.get("host") === WWW && ["GET", "HEAD"].includes(req.method)) return new NextResponse(null, { status: 308, headers: { Location: SITE + pathname + search } });
  const headers = new Headers(req.headers);
  headers.delete("x-origin-key");

  // The browser only ever talks to this site. API and media calls are passed on, so cookies stay first-party.
  if (pathname.startsWith("/api/v1/") || pathname.startsWith("/media/")) {
    const ip = visitor(req);
    if (ip) headers.set("x-forwarded-for", ip);
    else headers.delete("x-forwarded-for");
    return NextResponse.rewrite(new URL(API + pathname + search), { request: { headers } });
  }

  const nonce = btoa(crypto.randomUUID());
  const csp = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${dev ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'", // inline style attributes drive the animations
    `img-src 'self' data: blob: https://*.razorpay.com https://www.google-analytics.com https://i.ytimg.com${MEDIA}`,
    `media-src 'self'${MEDIA}`,
    "font-src 'self' data:",
    "connect-src 'self' https://*.razorpay.com https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com",
    "frame-src https://api.razorpay.com https://checkout.razorpay.com https://www.youtube-nocookie.com https://challenges.cloudflare.com",
    "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'none'",
    ...(SITE.startsWith("https://") ? ["upgrade-insecure-requests"] : []),
  ].join("; ");
  headers.set("x-nonce", nonce);
  headers.set("content-security-policy", csp);
  const res = NextResponse.next({ request: { headers } });
  res.headers.set("Content-Security-Policy", csp);
  res.headers.set("X-Content-Type-Options", "nosniff");
  res.headers.set("X-Frame-Options", "DENY");
  res.headers.set("Cross-Origin-Opener-Policy", "same-origin-allow-popups"); // Razorpay and Google open their own window
  res.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  res.headers.set("Permissions-Policy", "camera=(), microphone=(), geolocation=(), usb=(), serial=(), bluetooth=(), browsing-topics=()");
  if (SITE.startsWith("https://")) res.headers.set("Strict-Transport-Security", "max-age=31536000; includeSubDomains");
  if (/^\/(account|checkout|admin|order|quotations|login|reset-password)/.test(pathname)) res.headers.set("X-Robots-Tag", "noindex, nofollow");
  return res;
}

export const config = { matcher: ["/((?!_next/static|_next/image|favicon.ico|icon.svg|.*\\.(?:png|jpg|svg|webp|avif|woff2|txt|xml|webmanifest)$).*)", "/api/v1/:path*", "/media/:path*"] };
