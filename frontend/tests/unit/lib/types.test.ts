/**
 * Shape contracts for `lib/types.ts` constants the rest of the app depends on.
 *
 * These started as regression tests for a bug where every OpenAI-backed
 * generation failed with `Responses.create() got an unexpected keyword argument
 * 'verbosity'` — the legacy flat ``{verbosity, reasoning_effort}`` shape was
 * spread as top-level kwargs to the SDK, which only accepts the nested
 * ``reasoning: {effort}`` (shared `Reasoning` param) and ``text: {verbosity}``
 * (`ResponseTextConfigParam`) shapes. The assertions below pin the shape so
 * a future revert is caught at test time, not at runtime in production.
 */

import { describe, it, expect } from "vitest";

import { DEFAULT_MODEL_PARAMS, PROVIDERS } from "@/lib/types";

describe("DEFAULT_MODEL_PARAMS", () => {
  it("has an entry for every supported provider", () => {
    for (const provider of PROVIDERS) {
      expect(DEFAULT_MODEL_PARAMS[provider]).toBeDefined();
    }
  });

  describe("OpenAI", () => {
    const openai = DEFAULT_MODEL_PARAMS.OpenAI;

    it("nests reasoning effort under `reasoning.effort` (not the flat `reasoning_effort` kwarg)", () => {
      expect(openai).not.toHaveProperty("reasoning_effort");
      expect(openai.reasoning).toEqual({ effort: "medium" });
    });

    it("nests verbosity under `text.verbosity` (not the flat `verbosity` kwarg)", () => {
      expect(openai).not.toHaveProperty("verbosity");
      expect(openai.text).toEqual({ verbosity: "medium" });
    });
  });

  describe("Anthropic", () => {
    const anthropic = DEFAULT_MODEL_PARAMS.Anthropic;

    it("uses temperature as a top-level Messages-API kwarg", () => {
      expect(anthropic.temperature).toBe(1.0);
    });
  });
});
