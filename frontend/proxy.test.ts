import { NextRequest } from "next/server";
import { afterEach, expect, it, vi } from "vitest";

afterEach(() => { vi.unstubAllEnvs(); vi.resetModules(); });

/** What the API receives as the visitor's address. */
async function seen(env: Record<string, string>, headers: Record<string, string>) {
  for (const [k, v] of Object.entries(env)) vi.stubEnv(k, v);
  const { proxy } = await import("./proxy");
  return proxy(new NextRequest("http://shop.test/api/v1/cart", { headers })).headers.get("x-middleware-request-x-forwarded-for");
}

const railway = { CLIENT_IP_HEADER: "x-real-ip", TRUSTED_PROXY_COUNT: "2" };

it("takes the visitor from the header the hosting writes, and not Cloudflare's address", async () => {
  expect(await seen(railway, { "x-real-ip": "2001:db8::7", "x-forwarded-for": "172.68.242.12, 152.233.30.102" })).toBe("2001:db8::7");
});

it("does not guess from x-forwarded-for when that header is missing", async () => {
  expect(await seen(railway, { "x-forwarded-for": "198.51.100.9, 152.233.30.102" })).toBeNull();
});

it("counts from the right without such a header, so a client cannot choose its address", async () => {
  expect(await seen({ CLIENT_IP_HEADER: "", TRUSTED_PROXY_COUNT: "1" }, { "x-real-ip": "198.51.100.8", "x-forwarded-for": "198.51.100.9, 203.0.113.5" })).toBe("203.0.113.5");
});
