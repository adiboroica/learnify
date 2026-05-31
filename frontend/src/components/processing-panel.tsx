"use client";

import { ProgressBar } from "@/components/progress-bar";
import type { ProgressUpdate } from "@/lib/types/api";

interface ProcessingPanelProps {
  /** True while a request is in flight. Drives the loading-bar visibility. */
  isProcessing: boolean;
  /** Latest SSE event, or null when no event has arrived yet. */
  progress: ProgressUpdate | null;
  /** Per-section error messages collected during the run. Shown after the
   *  run finishes — never while still processing (the bar carries the live
   *  message in that window). */
  sectionErrors: string[];
  /** Banner copy used after the action verb, e.g. ``"failed to summarize"``
   *  or ``"failed to generate quizzes"``. */
  sectionErrorLabel: string;
}

const isCancelled = (progress: ProgressUpdate | null) =>
  progress?.status === "cancelled";

/**
 * Loading + per-section-error feedback for the AI generation pages.
 *
 * Two design decisions worth pinning down:
 *
 * 1. The ``ProgressBar`` is rendered the moment ``isProcessing`` flips on,
 *    not the moment a ``progress`` event arrives. Backend SSE events can
 *    bundle into a single network chunk (e.g. when every section errors
 *    out fast) and React 18 batches state updates across them — without
 *    an ``isProcessing``-keyed render the bar would never appear at all.
 *    The default ``"Processing your document…"`` message bridges the gap
 *    between click and first event.
 *
 * 2. Per-section failures are reported by the backend as
 *    ``status: "processing"`` events with messages like
 *    ``"Error summarizing section 1: …"``. Callers collect those into
 *    ``sectionErrors`` and we render an amber banner once the run
 *    completes — without it the user sees ``[Error: Could not summarize
 *    this section]`` placeholder text inside the result and has no idea
 *    a failure happened.
 */
export function ProcessingPanel({
  isProcessing,
  progress,
  sectionErrors,
  sectionErrorLabel,
}: ProcessingPanelProps) {
  return (
    <>
      {isProcessing && (
        <ProgressBar
          current={progress?.current ?? 0}
          total={progress?.total ?? 0}
          message={progress?.message ?? "Processing your document…"}
        />
      )}

      {!isProcessing && isCancelled(progress) && (
        <div className="p-4 rounded-lg bg-amber-50 text-amber-800 text-sm dark:bg-amber-950 dark:text-amber-200">
          {progress?.message ?? "Cancelled"}
          {progress?.result ? " — partial result below" : ""}
        </div>
      )}

      {!isProcessing && !isCancelled(progress) && sectionErrors.length > 0 && (
        <div className="p-4 rounded-lg bg-amber-50 text-amber-800 text-sm dark:bg-amber-950 dark:text-amber-200 space-y-2">
          <p className="font-medium">
            {sectionErrors.length} section{sectionErrors.length === 1 ? "" : "s"} {sectionErrorLabel}
          </p>
          <ul className="list-disc list-inside space-y-1 font-mono text-xs">
            {sectionErrors.map((m, i) => (
              <li key={i}>{m}</li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}
