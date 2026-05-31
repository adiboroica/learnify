/** SSE (Server-Sent Events) client helper. */

import type { ProgressUpdate } from "@/lib/types/api";

export async function* parseSSE(
  response: Response
): AsyncGenerator<ProgressUpdate> {
  const reader = response.body?.getReader();
  if (!reader) throw new Error("No response body");

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (line.startsWith("data: ")) {
        const data = JSON.parse(line.slice(6)) as ProgressUpdate;
        yield data;
      }
    }
  }
}
