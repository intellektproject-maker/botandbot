import type { NextConfig } from "next";

const mediaHost = process.env.MEDIA_HOST; // the public hostname of the S3/R2 bucket, when product photos live there

const config: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  reactStrictMode: true,
  devIndicators: false,
  agentRules: false,
  images: {
    formats: ["image/avif", "image/webp"],
    qualities: [75, 82],
    minimumCacheTTL: 86400,
    localPatterns: [{ pathname: "/media/**" }, { pathname: "/studio/**" }],
    remotePatterns: mediaHost ? [{ protocol: "https", hostname: mediaHost }] : [],
  },
  experimental: { proxyClientMaxBodySize: "13mb", optimizePackageImports: ["lucide-react", "recharts", "radix-ui"] },
};

export default config;
