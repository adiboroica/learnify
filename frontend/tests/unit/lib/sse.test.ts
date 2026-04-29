import { describe, it, expect } from "vitest";

import { parseSSE } from "@/lib/sse";

/**
 * Build a Response whose body streams the given chunks (each is a string).
 * Each chunk is encoded with TextEncoder so parseSSE's TextDecoder reads it.
 */
function streamingResponse(chunks: string[]): Response {
  const encoder = new TextEncoder();
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk));
      }
      controller.close();
    },
  });
  return new Response(stream);
}

async function collect<T>(gen: AsyncIterable<T>): Promise<T[]> {
  const out: T[] = [];
  for await (const item of gen) out.push(item);
  return out;
}

describe("parseSSE", () => {
  it("yields one ProgressUpdate per data: line", async () => {
    const body = [
      'data: {"status":"started","message":"go","total":2}\n',
      'data: {"status":"complete","message":"done","total":2,"current":2}\n',
    ];
    const events = await collect(parseSSE(streamingResponse(body)));
    expect(events).toHaveLength(2);
    expect(events[0].status).toBe("started");
    expect(events[1].status).toBe("complete");
    expect(events[1].current).toBe(2);
  });

  it("ignores non-data lines", async () => {
    const body = [
      ': comment\n',
      'event: ping\n',
      'data: {"status":"started","message":"go"}\n',
    ];
    const events = await collect(parseSSE(streamingResponse(body)));
    expect(events).toHaveLength(1);
    expect(events[0].status).toBe("started");
  });

  it("handles a single event split across two stream chunks", async () => {
    // The reader gets the first half of the line, then the second half.
    const body = [
      'data: {"status":"start',
      'ed","message":"go"}\n',
    ];
    const events = await collect(parseSSE(streamingResponse(body)));
    expect(events).toHaveLength(1);
    expect(events[0].status).toBe("started");
  });

  it("yields nothing for an empty stream", async () => {
    const events = await collect(parseSSE(streamingResponse([])));
    expect(events).toEqual([]);
  });

  it("throws when the response has no body", async () => {
    // Response constructed without a body — body is null.
    const r = new Response(null);
    await expect(async () => {
      for await (const _ of parseSSE(r)) {
        /* no-op */
      }
    }).rejects.toThrow("No response body");
  });
});
