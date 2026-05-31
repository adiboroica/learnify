/**
 * Shape contracts for the model catalog the rest of the app depends on.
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

import {
  getDefaultModelParams,
  getProviderModels,
  MODEL_CATALOG,
  PROVIDERS,
} from "@/lib/types/models";

describe("model catalog", () => {
  it("has at least one model for every supported provider", () => {
    for (const provider of PROVIDERS) {
      expect(getProviderModels(provider).length).toBeGreaterThan(0);
    }
  });

  it("gives every model a provider and default params", () => {
    for (const model of MODEL_CATALOG) {
      expect(model.id).toBeTruthy();
      expect(PROVIDERS).toContain(model.provider);
      expect(model.defaultParams).toBeDefined();
      expect(Object.keys(model.defaultParams)).not.toHaveLength(0);
    }
  });

  it("derives provider model lists from the catalog", () => {
    expect(getProviderModels("OpenAI")).toEqual([
      "gpt-5.5",
      "gpt-5.4",
      "gpt-5.4-mini",
      "gpt-5.4-nano",
    ]);
    expect(getProviderModels("Anthropic")).toEqual([
      "claude-haiku-4-5-latest",
      "claude-sonnet-4-6-latest",
      "claude-opus-4-6-latest",
    ]);
  });

  describe("OpenAI", () => {
    const gpt55 = getDefaultModelParams("OpenAI", "gpt-5.5");
    const lowerOpenAIModels = ["gpt-5.4", "gpt-5.4-mini", "gpt-5.4-nano"];

    it("nests reasoning effort under `reasoning.effort` (not the flat `reasoning_effort` kwarg)", () => {
      expect(gpt55).not.toHaveProperty("reasoning_effort");
      expect(gpt55.reasoning).toEqual({ effort: "high" });
    });

    it("nests verbosity under `text.verbosity` (not the flat `verbosity` kwarg)", () => {
      expect(gpt55).not.toHaveProperty("verbosity");
      expect(gpt55.text).toEqual({ verbosity: "high" });
    });

    it("keeps lower OpenAI models at medium reasoning and verbosity", () => {
      for (const model of lowerOpenAIModels) {
        expect(getDefaultModelParams("OpenAI", model)).toEqual({
          reasoning: { effort: "medium" },
          text: { verbosity: "medium" },
        });
      }
    });
  });

  describe("Anthropic", () => {
    it("uses temperature as a top-level Messages-API kwarg", () => {
      for (const model of getProviderModels("Anthropic")) {
        expect(getDefaultModelParams("Anthropic", model)).toEqual({
          temperature: 1.0,
        });
      }
    });
  });
});
