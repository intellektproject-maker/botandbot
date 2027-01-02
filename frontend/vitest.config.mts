import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@": fileURLToPath(new URL(".", import.meta.url)).replace(/\/$/, "") } },
  test: { include: ["*.test.ts", "lib/**/*.test.ts", "components/**/*.test.tsx"], environment: "node" },
});
