/**
 * Vitest setup file for jsdom unit tests.
 *
 * jsdom doesn't ship URL.createObjectURL / URL.revokeObjectURL — define them
 * as vitest mocks so vi.spyOn() can replace them in individual tests.
 */

import { afterEach, vi } from "vitest";
import { cleanup } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

// Auto-cleanup the rendered DOM between tests so leftover nodes from
// the previous test don't pollute selectors in the next one.
afterEach(() => {
  cleanup();
});

if (typeof URL.createObjectURL !== "function") {
  URL.createObjectURL = vi.fn(() => "blob:stub");
}
if (typeof URL.revokeObjectURL !== "function") {
  URL.revokeObjectURL = vi.fn();
}
