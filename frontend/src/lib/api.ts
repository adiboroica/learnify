/** API client for the Learnify backend. */

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8080";

export interface AppInfo {
  supported_types: {
    extract_content: string[];
    extract_images: string[];
    generate_summary: string[];
    generate_quizzes: string[];
  };
}

export async function fetchInfo(): Promise<AppInfo> {
  const response = await fetch(`${API_URL}/api/info`);
  if (!response.ok) throw new Error("Failed to fetch app info");
  return response.json();
}

export async function extractDocument(
  file: File,
  options: { maxDepth?: number; includeImages?: boolean; imageDpi?: number } = {}
) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("max_depth", String(options.maxDepth ?? 1));
  formData.append("include_images", String(options.includeImages ?? true));
  formData.append("image_dpi", String(options.imageDpi ?? 300));

  const response = await fetch(`${API_URL}/api/extract/content`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || "Failed to extract document");
  }

  return response.json();
}

export async function extractImages(
  file: File,
  options: { imageDpi?: number } = {}
): Promise<Blob> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("image_dpi", String(options.imageDpi ?? 300));

  const response = await fetch(`${API_URL}/api/extract/images`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || "Failed to extract images");
  }

  return response.blob();
}

/** SSE-streamed AI endpoints — currently summary + quizzes. */
export type StreamEndpoint = "generate/summary" | "generate/quizzes";

export function streamProcess(
  endpoint: StreamEndpoint,
  file: File,
  options: {
    model: string;
    prompt: string;
    maxDepth?: number;
    includeImages?: boolean;
    imageDpi?: number;
    modelParams?: Record<string, unknown>;
  }
): { response: Promise<Response>; abort: () => void } {
  const controller = new AbortController();

  const formData = new FormData();
  formData.append("file", file);
  formData.append("model", options.model);
  formData.append("prompt", options.prompt);
  formData.append("max_depth", String(options.maxDepth ?? 1));
  formData.append("include_images", String(options.includeImages ?? true));
  formData.append("image_dpi", String(options.imageDpi ?? 300));
  formData.append("model_params", JSON.stringify(options.modelParams ?? {}));

  const response = fetch(`${API_URL}/api/${endpoint}`, {
    method: "POST",
    body: formData,
    signal: controller.signal,
  });

  return { response, abort: () => controller.abort() };
}
