import { defineConfig, devices } from "@playwright/test";

/** Browser tests. They need the test backend (scripts/test-stack.sh) and a store on port 3000 that points at it.
 *  Razorpay and Shiprocket are local stand-ins here, so a pass says nothing about the live accounts.
 *  CHROMIUM_PATH: use a browser that is already on the machine instead of the one Playwright downloads. */
export default defineConfig({
  testDir: "./e2e", timeout: 60_000, expect: { timeout: 12_000 }, retries: process.env.CI ? 1 : 0, workers: process.env.CI ? 2 : 3, reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: process.env.E2E_URL ?? "http://localhost:3000", trace: "retain-on-failure", reducedMotion: "reduce", ...(process.env.CHROMIUM_PATH && { launchOptions: { executablePath: process.env.CHROMIUM_PATH } }) } as object,
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1366, height: 860 } } },
    { name: "phone", use: { ...devices["Pixel 7"] }, testMatch: /(purchase|layout)\.spec\.ts/ },
  ],
});
