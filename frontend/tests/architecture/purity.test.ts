/**
 * Architecture purity test.
 *
 * Statement-level rules that aren't expressible as edge contracts. Enforces:
 *   - No file under `src/lib/**` imports from `"react"` or `"react-dom"`.
 *     The lib layer is framework-agnostic — pure fetch, pure stream parsing,
 *     plain DOM helpers — never React.
 */

import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";

import { describe, it, expect } from "vitest";

const PROJECT_ROOT = resolve(__dirname, "..", "..");
const LIB_ROOT = resolve(PROJECT_ROOT, "src", "lib");

const collectTsFiles = (dir: string, into: string[] = []): string[] => {
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    const stat = statSync(full);
    if (stat.isDirectory()) {
      collectTsFiles(full, into);
    } else if (/\.(ts|tsx)$/.test(entry)) {
      into.push(full);
    }
  }
  return into;
};

describe("architecture purity", () => {
  it("lib/ does not import React or react-dom", () => {
    const files = collectTsFiles(LIB_ROOT);
    const offenders: string[] = [];
    for (const file of files) {
      const contents = readFileSync(file, "utf-8");
      if (/from\s+["']react(-dom)?["']/.test(contents)) {
        offenders.push(file);
      }
    }
    expect(
      offenders,
      `lib/ must stay framework-agnostic. Offenders:\n${offenders.join("\n")}`,
    ).toEqual([]);
  });
});
