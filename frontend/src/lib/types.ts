/** Content block types matching the backend API. */

export interface TextContent {
  type: "text";
  text: string;
}

export interface ImageContent {
  type: "image";
  image_url: string;
}

export type ContentBlock = TextContent | ImageContent;

export interface Section {
  level: number;
  title: string;
  content: ContentBlock[];
  children: Section[];
}

export interface DocumentMetadata {
  title: string | null;
  author: string | null;
}

export interface ExtractResponse {
  metadata: DocumentMetadata;
  sections: Section[];
}

export interface ResultSection {
  level: number;
  title: string;
  content: string;
  children: ResultSection[];
}

export interface ProgressUpdate {
  status:
    | "started"
    | "processing"
    | "chunking"
    | "reducing"
    | "complete"
    | "cancelled"
    | "error";
  message: string;
  current?: number;
  total?: number;
  /** Server-assigned id, present on the first event of a run so the client
   *  can wire reconnect/cancel. */
  job_id?: string;
  result?: string;
  /** Doc-title-rooted result tree. Present on `complete` and (with
   *  partial content) `cancelled`. The root carries the document title;
   *  the chapters live in its `children`. */
  result_section?: ResultSection;
}

/** Available AI models. */
export const OPENAI_MODELS = [
  "gpt-5.5",
  "gpt-5.4",
  "gpt-5.4-mini",
  "gpt-5.4-nano",
] as const;

export const ANTHROPIC_MODELS = [
  "claude-haiku-4-5-latest",
  "claude-sonnet-4-6-latest",
  "claude-opus-4-6-latest",
] as const;

export type AIModel = (typeof OPENAI_MODELS)[number] | (typeof ANTHROPIC_MODELS)[number];

export const PROVIDERS = ["OpenAI", "Anthropic"] as const;
export type AIProvider = (typeof PROVIDERS)[number];

export const MODELS_BY_PROVIDER: Record<AIProvider, readonly string[]> = {
  OpenAI: OPENAI_MODELS,
  Anthropic: ANTHROPIC_MODELS,
};

/** Default model parameters per provider.
 *
 * The shape mirrors what each provider's SDK accepts — these are spread as
 * top-level kwargs into `responses.create()` (OpenAI) or `messages.create()`
 * (Anthropic), so any unknown keys are rejected. OpenAI Responses API nests
 * reasoning effort under `reasoning.effort` and verbosity under
 * `text.verbosity` (the flat `reasoning_effort` / `verbosity` kwargs are
 * not accepted).
 */
export const DEFAULT_MODEL_PARAMS: Record<AIProvider, Record<string, unknown>> = {
  OpenAI: {
    reasoning: { effort: "medium" },
    text: { verbosity: "medium" },
  },
  Anthropic: {
    temperature: 1.0,
  },
};

