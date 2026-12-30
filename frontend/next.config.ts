import type { NextConfig } from "next";

const mediaHost = process.env.MEDIA_HOST; // the public hostname of the S3/R2 bucket, when product photos live there

const config: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  reactStrictMode: true,
  devIndicators: false,
  agentRules: false,
  images: {
    formats: ["image/webp"], // AVIF is a little smaller but takes about ten times longer to make, which the first visitor waits for
    qualities: [75, 82],
    minimumCacheTTL: 2678400, // uploaded pictures get a new name each time, so a month is safe
    localPatterns: [{ pathname: "/media/**" }, { pathname: "/studio/**" }],
    remotePatterns: mediaHost ? [{ protocol: "https", hostname: mediaHost }] : [],
  },
  // proxy.ts sets the headers for pages. These files do not pass through it.
  headers: async () => ["/:file(robots.txt|sitemap.xml|manifest.webmanifest|icon.svg|favicon.ico)", "/_next/static/:path*", "/_next/image", "/studio/:path*"].map((source) => ({ source, headers: [{ key: "X-Content-Type-Options", value: "nosniff" }] })),
  experimental: { proxyClientMaxBodySize: "13mb", optimizePackageImports: ["lucide-react", "recharts", "radix-ui"] },
};

export default config;
