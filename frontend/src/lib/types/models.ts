export type ModelParams = Record<string, unknown>;

const OPENAI_MEDIUM_PARAMS = {
  reasoning: { effort: "medium" },
  text: { verbosity: "medium" },
} satisfies ModelParams;

const OPENAI_HIGH_PARAMS = {
  reasoning: { effort: "high" },
  text: { verbosity: "high" },
} satisfies ModelParams;

const ANTHROPIC_DEFAULT_PARAMS = {
  temperature: 1.0,
} satisfies ModelParams;

/** Single source of truth for frontend model metadata and defaults. */
export const MODEL_CATALOG = [
  {
    id: "gpt-5.5",
    provider: "OpenAI",
    defaultParams: OPENAI_HIGH_PARAMS,
  },
  {
    id: "gpt-5.4",
    provider: "OpenAI",
    defaultParams: OPENAI_MEDIUM_PARAMS,
  },
  {
    id: "gpt-5.4-mini",
    provider: "OpenAI",
    defaultParams: OPENAI_MEDIUM_PARAMS,
  },
  {
    id: "gpt-5.4-nano",
    provider: "OpenAI",
    defaultParams: OPENAI_MEDIUM_PARAMS,
  },
  {
    id: "claude-haiku-4-5-latest",
    provider: "Anthropic",
    defaultParams: ANTHROPIC_DEFAULT_PARAMS,
  },
  {
    id: "claude-sonnet-4-6-latest",
    provider: "Anthropic",
    defaultParams: ANTHROPIC_DEFAULT_PARAMS,
  },
  {
    id: "claude-opus-4-6-latest",
    provider: "Anthropic",
    defaultParams: ANTHROPIC_DEFAULT_PARAMS,
  },
] as const;

export type ModelCatalogEntry = (typeof MODEL_CATALOG)[number];
export type AIModel = ModelCatalogEntry["id"];
export type AIProvider = ModelCatalogEntry["provider"];

export const PROVIDERS = Array.from(
  new Set(MODEL_CATALOG.map((model) => model.provider)),
) as AIProvider[];

export function getProviderModels(provider: AIProvider): AIModel[] {
  return MODEL_CATALOG.filter((model) => model.provider === provider).map(
    (model) => model.id,
  );
}

export function getDefaultModelParams(
  provider: AIProvider,
  model: string,
): ModelParams {
  const entry = MODEL_CATALOG.find(
    (catalogModel) =>
      catalogModel.provider === provider && catalogModel.id === model,
  );
  if (entry) return entry.defaultParams;

  const fallback = MODEL_CATALOG.find(
    (catalogModel) => catalogModel.provider === provider,
  );
  if (!fallback) {
    throw new Error(`No models configured for provider: ${provider}`);
  }
  return fallback.defaultParams;
}
