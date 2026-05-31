/**
 * Architecture rules — enforces the layering documented in `frontend/README.md`.
 *
 * Run via `npm run test:arch` or as part of `npm test` (Vitest wraps it).
 */

module.exports = {
  forbidden: [
    {
      name: "types-leaf",
      severity: "error",
      comment:
        "src/lib/types/ is a leaf — must not import from anywhere else under src/.",
      from: { path: "^src/lib/types/" },
      to: { path: "^src/(?!lib/types/)" },
    },
    {
      name: "lib-no-internal-imports",
      severity: "error",
      comment: "src/lib/ may not import from app, components, or hooks.",
      from: { path: "^src/lib" },
      to: { path: "^src/(app|components|hooks)" },
    },
    {
      name: "hooks-only-from-lib",
      severity: "error",
      comment: "src/hooks/ imports only from src/lib/.",
      from: { path: "^src/hooks" },
      to: { path: "^src/(app|components)" },
    },
    {
      name: "components-no-app",
      severity: "error",
      comment: "Components must not depend on pages.",
      from: { path: "^src/components" },
      to: { path: "^src/app" },
    },
    {
      name: "components-ui-leaf-ish",
      severity: "error",
      comment:
        "src/components/ui/ (shadcn primitives) imports only types and the cn() helper.",
      from: { path: "^src/components/ui" },
      to: {
        path: [
          "^src/lib/api",
          "^src/lib/sse",
          "^src/lib/download-json",
          "^src/lib/prompts",
          "^src/hooks",
          "^src/app",
          "^src/components/(?!ui)",
        ],
      },
    },
    {
      name: "pages-no-cross-page-imports",
      severity: "error",
      comment: "Pages cannot import from other pages.",
      from: { path: "^src/app/([^/]+)/" },
      to: { path: "^src/app/(?!$1/)([^/]+)/" },
    },
    {
      name: "no-circular",
      severity: "error",
      comment: "Forbid circular dependencies.",
      from: {},
      to: { circular: true },
    },
  ],
  options: {
    tsConfig: { fileName: "tsconfig.json" },
    doNotFollow: { path: "node_modules" },
    includeOnly: "^src",
    enhancedResolveOptions: {
      exportsFields: ["exports"],
      conditionNames: ["import", "require", "node", "default"],
    },
  },
};
