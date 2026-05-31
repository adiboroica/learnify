"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  cancelJob as cancelJobApi,
  reconnectToJob,
  streamProcess,
  type StreamEndpoint,
} from "@/lib/api";
import { parseSSE } from "@/lib/sse";
import type { ProgressUpdate, ResultSection } from "@/lib/types/api";

/** Owns the lifecycle of a single in-flight (or recently finished) AI
 *  generation. Drives state from the SSE stream and survives refresh/
 *  navigation by persisting the job id in localStorage. Pages just consume
 *  state and call `startJob` / `cancelJob`.
 *
 *  The mount-time reconnect runs automatically once per page mount. If the
 *  stored job_id is unknown to the backend (404), localStorage is cleared
 *  and the page falls back to clean state. */

export type GenerationKind = "summary" | "quizzes";

interface StoredJob {
  jobId: string;
  baseFilename: string;
}

interface StartArgs {
  file: File;
  model: string;
  prompt: string;
  maxDepth?: number;
  includeImages?: boolean;
  imageDpi?: number;
  modelParams?: Record<string, unknown>;
}

const storageKey = (kind: GenerationKind) => `learnify.${kind}.activeJob`;

const readStored = (kind: GenerationKind): StoredJob | null => {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(storageKey(kind));
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (typeof parsed?.jobId !== "string") return null;
    return parsed as StoredJob;
  } catch {
    return null;
  }
};

const writeStored = (kind: GenerationKind, value: StoredJob) => {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(storageKey(kind), JSON.stringify(value));
};

const clearStored = (kind: GenerationKind) => {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(storageKey(kind));
};

const baseFilenameOf = (file: File, suffix: string): string =>
  `${file.name.replace(/\.[^.]+$/, "")}_${suffix}`;

const TERMINAL_STATUSES = new Set<ProgressUpdate["status"]>([
  "complete",
  "cancelled",
  "error",
]);

export function useGenerationJob(kind: GenerationKind) {
  const [isProcessing, setIsProcessing] = useState(false);
  const [progress, setProgress] = useState<ProgressUpdate | null>(null);
  const [sectionErrors, setSectionErrors] = useState<string[]>([]);
  const [result, setResult] = useState<string | null>(null);
  const [resultSection, setResultSection] = useState<ResultSection | null>(null);
  const [baseFilename, setBaseFilename] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);

  const abortRef = useRef<(() => void) | null>(null);
  const hasReconnectedRef = useRef(false);

  /** Drain an SSE response into hook state. Used for both cold-start and
   *  reconnect flows — they only differ in how the Response is obtained. */
  const consumeStream = useCallback(
    async (
      res: Response,
      bookBaseFilename: string,
      onJobId?: (id: string) => void,
    ) => {
      if (!res.ok) {
        const errorJson = await res.json().catch(() => ({}));
        throw new Error(errorJson.detail || "Request failed");
      }
      const collected: string[] = [];
      for await (const update of parseSSE(res)) {
        if (update.job_id && onJobId) {
          onJobId(update.job_id);
        }
        setProgress(update);
        if (
          update.status === "processing" &&
          (update.message.startsWith("Error summarizing section") ||
            update.message.startsWith("Error generating quiz for section"))
        ) {
          collected.push(update.message);
          setSectionErrors([...collected]);
        }
        if (
          (update.status === "complete" || update.status === "cancelled") &&
          update.result
        ) {
          setResult(update.result);
          if (update.result_section) {
            setResultSection(update.result_section);
          }
          setBaseFilename(bookBaseFilename);
        }
        if (update.status === "error") {
          setError(update.message);
        }
        if (TERMINAL_STATUSES.has(update.status)) {
          clearStored(kind);
          setJobId(null);
        }
      }
    },
    [kind],
  );

  const startJob = useCallback(
    async (args: StartArgs) => {
      // Clear previous-run output before starting a new one.
      setIsProcessing(true);
      setProgress(null);
      setSectionErrors([]);
      setResult(null);
      setResultSection(null);
      setError(null);
      setJobId(null);

      const bookBaseFilename = baseFilenameOf(args.file, kind === "summary" ? "summary" : "quiz");

      const endpoint: StreamEndpoint =
        kind === "summary" ? "generate/summary" : "generate/quizzes";

      const { response, abort } = streamProcess(endpoint, args.file, {
        model: args.model,
        prompt: args.prompt,
        maxDepth: args.maxDepth,
        includeImages: args.includeImages,
        imageDpi: args.imageDpi,
        modelParams: args.modelParams,
      });
      abortRef.current = abort;

      try {
        const res = await response;
        await consumeStream(res, bookBaseFilename, (id) => {
          setJobId(id);
          writeStored(kind, { jobId: id, baseFilename: bookBaseFilename });
        });
      } catch (e) {
        if ((e as Error)?.name === "AbortError") {
          // Page-leave triggered abort — do NOT mark as error; the job
          // continues server-side and will reconnect on next visit.
          return;
        }
        setError(e instanceof Error ? e.message : "An error occurred");
      } finally {
        setIsProcessing(false);
        abortRef.current = null;
      }
    },
    [kind, consumeStream],
  );

  /** Clear the output panel. Used when the user picks a new file —
   *  prevents the previous run's result from sticking around above the
   *  new upload. Does NOT touch isProcessing/jobId; an in-flight run
   *  keeps running. */
  const clearOutput = useCallback(() => {
    setProgress(null);
    setSectionErrors([]);
    setResult(null);
    setResultSection(null);
    setError(null);
  }, []);

  const cancelJob = useCallback(async () => {
    if (!jobId) return;
    try {
      await cancelJobApi(jobId);
    } catch {
      // Surface only as a soft hint; the SSE stream will still deliver
      // (or have already delivered) the cancelled event.
    }
  }, [jobId]);

  // Mount-time reconnect. Runs once: a stored jobId triggers a /events
  // reconnect that streams replay+live until terminal.
  useEffect(() => {
    if (hasReconnectedRef.current) return;
    hasReconnectedRef.current = true;

    const stored = readStored(kind);
    if (!stored) return;

    const reconnect = async () => {
      setIsProcessing(true);
      setJobId(stored.jobId);

      const { response, abort } = reconnectToJob(stored.jobId);
      abortRef.current = abort;

      try {
        const res = await response;
        if (res.status === 404) {
          // Job evicted / unknown — drop the stored id and stay clean.
          clearStored(kind);
          setJobId(null);
          return;
        }
        await consumeStream(res, stored.baseFilename);
      } catch (e) {
        if ((e as Error)?.name === "AbortError") return;
        setError(e instanceof Error ? e.message : "Reconnect failed");
      } finally {
        setIsProcessing(false);
        abortRef.current = null;
      }
    };

    void reconnect();
  }, [kind, consumeStream]);

  // Free the HTTP socket when the component unmounts. The detached server
  // task keeps running and is resumable via the persisted jobId.
  useEffect(
    () => () => {
      abortRef.current?.();
    },
    [],
  );

  return {
    isProcessing,
    progress,
    sectionErrors,
    result,
    resultSection,
    baseFilename,
    error,
    jobId,
    startJob,
    cancelJob,
    clearOutput,
  };
}
