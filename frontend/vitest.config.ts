import { defineConfig } from "vitest/config";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "src"),
    },
  },
  // Use the automatic JSX runtime so test files don't need `import React`.
  esbuild: {
    jsx: "automatic",
  },
  test: {
    include: ["tests/**/*.test.{ts,tsx}"],
    // Architecture tests run in node (subprocess + fs).
    // Unit tests run in jsdom for DOM/component coverage.
    environmentMatchGlobs: [
      ["tests/architecture/**", "node"],
      ["tests/unit/**", "jsdom"],
    ],
    environment: "node",
    // Stub jsdom-missing globals (URL.createObjectURL etc.) before tests run.
    setupFiles: ["./tests/unit/_setup.ts"],
  },
});
