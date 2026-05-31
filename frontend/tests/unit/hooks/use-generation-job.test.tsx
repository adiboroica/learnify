/**
 * Unit tests for the useGenerationJob hook.
 *
 * The hook owns the lifecycle of an AI generation: cold start, refresh-
 * survival via localStorage, and cancel. Tests stub `@/lib/api` so the
 * SSE/HTTP plumbing is replaced with controllable promises and a parseSSE
 * generator that yields a programmer-supplied event sequence.
 */

import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";

import type { ProgressUpdate } from "@/lib/types/api";

const streamProcessMock = vi.fn();
const reconnectToJobMock = vi.fn();
const cancelJobApiMock = vi.fn();
const parseSSEMock = vi.fn();

vi.mock("@/lib/api", () => ({
  streamProcess: (...args: unknown[]) => streamProcessMock(...args),
  reconnectToJob: (...args: unknown[]) => reconnectToJobMock(...args),
  cancelJob: (...args: unknown[]) => cancelJobApiMock(...args),
}));

vi.mock("@/lib/sse", () => ({
  parseSSE: (...args: unknown[]) => parseSSEMock(...args),
}));

// Import after mocks are wired.
import { useGenerationJob } from "@/hooks/use-generation-job";

function asyncGen(events: ProgressUpdate[]): AsyncGenerator<ProgressUpdate> {
  return (async function* () {
    for (const event of events) {
      yield event;
    }
  })();
}

const okResponse = (status = 200): Response =>
  ({
    ok: status >= 200 && status < 300,
    status,
    json: async () => ({}),
  }) as Response;

const file = (name = "doc.pdf"): File =>
  new File(["x"], name, { type: "application/pdf" });

beforeEach(() => {
  streamProcessMock.mockReset();
  reconnectToJobMock.mockReset();
  cancelJobApiMock.mockReset();
  parseSSEMock.mockReset();
  window.localStorage.clear();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("useGenerationJob — cold start", () => {
  it("captures job_id from the first event, persists it, and drives state", async () => {
    const events: ProgressUpdate[] = [
      { status: "started", message: "go", total: 1, job_id: "JOB-1" },
      {
        status: "complete",
        message: "done",
        result: "# Result",
        result_section: {
          level: 0,
          title: "Result",
          content: "",
          children: [
            { level: 1, title: "Ch", content: "x", children: [] },
          ],
        },
      },
    ];
    streamProcessMock.mockReturnValue({
      response: Promise.resolve(okResponse()),
      abort: () => {},
    });
    parseSSEMock.mockImplementation(() => asyncGen(events));

    const { result } = renderHook(() => useGenerationJob("summary"));

    await act(async () => {
      await result.current.startJob({
        file: file("intro-networking.pdf"),
        model: "gpt-5.4-nano",
        prompt: "Summarize.",
      });
    });

    expect(result.current.result).toBe("# Result");
    expect(result.current.resultSection?.title).toBe("Result");
    expect(result.current.resultSection?.children).toHaveLength(1);
    expect(result.current.baseFilename).toBe("intro-networking_summary");
    expect(result.current.isProcessing).toBe(false);
    // Storage cleared on terminal status
    expect(window.localStorage.getItem("learnify.summary.activeJob")).toBeNull();
  });

  it("writes the job to localStorage when the first event arrives, before completion", async () => {
    // Resolve the response after a tick so we can observe storage between
    // first-event and terminal.
    let yieldNext: (() => void) | null = null;
    const events: AsyncGenerator<ProgressUpdate> = (async function* () {
      yield { status: "started", message: "go", total: 1, job_id: "JOB-2" };
      await new Promise<void>((r) => {
        yieldNext = r;
      });
      yield { status: "complete", message: "done", result: "ok" };
    })();
    streamProcessMock.mockReturnValue({
      response: Promise.resolve(okResponse()),
      abort: () => {},
    });
    parseSSEMock.mockImplementation(() => events);

    const { result } = renderHook(() => useGenerationJob("summary"));

    let startPromise!: Promise<void>;
    act(() => {
      startPromise = result.current.startJob({
        file: file(),
        model: "gpt-5.4-nano",
        prompt: "Summarize.",
      });
    });

    await waitFor(() => {
      expect(window.localStorage.getItem("learnify.summary.activeJob")).not.toBeNull();
    });
    const stored = JSON.parse(
      window.localStorage.getItem("learnify.summary.activeJob")!,
    );
    expect(stored.jobId).toBe("JOB-2");

    // Let the generator finish.
    await act(async () => {
      yieldNext!();
      await startPromise;
    });

    // After terminal, storage is cleared.
    expect(window.localStorage.getItem("learnify.summary.activeJob")).toBeNull();
  });
});

describe("useGenerationJob — section error collection", () => {
  it("collects per-section errors with the summary-page prefix", async () => {
    const events: ProgressUpdate[] = [
      { status: "started", message: "go", job_id: "JOB-3" },
      {
        status: "processing",
        message: "Error summarizing section 1 ('A'): ValueError: oops",
      },
      { status: "complete", message: "done", result: "ok" },
    ];
    streamProcessMock.mockReturnValue({
      response: Promise.resolve(okResponse()),
      abort: () => {},
    });
    parseSSEMock.mockImplementation(() => asyncGen(events));

    const { result } = renderHook(() => useGenerationJob("summary"));

    await act(async () => {
      await result.current.startJob({
        file: file(),
        model: "gpt-5.4-nano",
        prompt: "Summarize.",
      });
    });

    expect(result.current.sectionErrors).toEqual([
      "Error summarizing section 1 ('A'): ValueError: oops",
    ]);
  });

  it("collects per-section errors with the quizzes-page prefix", async () => {
    const events: ProgressUpdate[] = [
      { status: "started", message: "go", job_id: "JOB-4" },
      {
        status: "processing",
        message: "Error generating quiz for section 1 ('A'): ValueError: oops",
      },
      { status: "complete", message: "done", result: "ok" },
    ];
    streamProcessMock.mockReturnValue({
      response: Promise.resolve(okResponse()),
      abort: () => {},
    });
    parseSSEMock.mockImplementation(() => asyncGen(events));

    const { result } = renderHook(() => useGenerationJob("quizzes"));

    await act(async () => {
      await result.current.startJob({
        file: file(),
        model: "gpt-5.4-nano",
        prompt: "Generate quizzes.",
      });
    });

    expect(result.current.sectionErrors).toEqual([
      "Error generating quiz for section 1 ('A'): ValueError: oops",
    ]);
  });
});

describe("useGenerationJob — cancel + partial result", () => {
  it("cancelJob calls the API, and the cancelled SSE event populates partial result", async () => {
    let yieldNext: (() => void) | null = null;
    const events: AsyncGenerator<ProgressUpdate> = (async function* () {
      yield { status: "started", message: "go", job_id: "JOB-5" };
      await new Promise<void>((r) => {
        yieldNext = r;
      });
      yield {
        status: "cancelled",
        message: "Cancelled at section 1/3",
        current: 1,
        total: 3,
        result: "## 1️⃣ Ch1\n\npartial",
        result_section: {
          level: 0,
          title: "Doc",
          content: "",
          children: [{ level: 1, title: "Ch1", content: "partial", children: [] }],
        },
      };
    })();
    streamProcessMock.mockReturnValue({
      response: Promise.resolve(okResponse()),
      abort: () => {},
    });
    parseSSEMock.mockImplementation(() => events);
    cancelJobApiMock.mockResolvedValue(undefined);

    const { result } = renderHook(() => useGenerationJob("summary"));

    let startPromise!: Promise<void>;
    act(() => {
      startPromise = result.current.startJob({
        file: file(),
        model: "gpt-5.4-nano",
        prompt: "Summarize.",
      });
    });

    await waitFor(() => expect(result.current.jobId).toBe("JOB-5"));

    await act(async () => {
      await result.current.cancelJob();
    });
    expect(cancelJobApiMock).toHaveBeenCalledWith("JOB-5");

    await act(async () => {
      yieldNext!();
      await startPromise;
    });

    expect(result.current.result).toBe("## 1️⃣ Ch1\n\npartial");
    expect(result.current.resultSection?.children).toHaveLength(1);
    // Storage cleared on terminal status
    expect(window.localStorage.getItem("learnify.summary.activeJob")).toBeNull();
  });

  it("cancelJob is a no-op when there's no active jobId", async () => {
    const { result } = renderHook(() => useGenerationJob("summary"));
    await act(async () => {
      await result.current.cancelJob();
    });
    expect(cancelJobApiMock).not.toHaveBeenCalled();
  });
});

describe("useGenerationJob — refresh-survival", () => {
  it("reconnects on mount when localStorage has a stored job", async () => {
    window.localStorage.setItem(
      "learnify.summary.activeJob",
      JSON.stringify({ jobId: "JOB-6", baseFilename: "intro_summary" }),
    );

    reconnectToJobMock.mockReturnValue({
      response: Promise.resolve(okResponse()),
      abort: () => {},
    });
    parseSSEMock.mockImplementation(() =>
      asyncGen([
        { status: "started", message: "go", job_id: "JOB-6" },
        { status: "complete", message: "done", result: "ok" },
      ]),
    );

    const { result } = renderHook(() => useGenerationJob("summary"));

    await waitFor(() => {
      expect(reconnectToJobMock).toHaveBeenCalledWith("JOB-6");
    });
    await waitFor(() => {
      expect(result.current.result).toBe("ok");
    });
    expect(result.current.baseFilename).toBe("intro_summary");
  });

  it("clears storage when reconnect returns 404", async () => {
    window.localStorage.setItem(
      "learnify.summary.activeJob",
      JSON.stringify({ jobId: "GONE", baseFilename: "x" }),
    );

    reconnectToJobMock.mockReturnValue({
      response: Promise.resolve(okResponse(404)),
      abort: () => {},
    });
    // parseSSE shouldn't be called on the 404 path, but stub it just in case
    parseSSEMock.mockImplementation(() => asyncGen([]));

    renderHook(() => useGenerationJob("summary"));

    await waitFor(() => {
      expect(window.localStorage.getItem("learnify.summary.activeJob")).toBeNull();
    });
  });
});
