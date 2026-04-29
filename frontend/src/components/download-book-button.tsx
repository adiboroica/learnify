"use client";

import { useEffect, useRef, useState } from "react";
import { Download, ChevronDown, Loader2 } from "lucide-react";
import { downloadExtractedJson } from "@/lib/download-json";

interface DownloadBookButtonProps {
  /** The uploaded file. Component renders nothing when null. */
  file: File | null;
  /** Extraction settings forwarded to the "as JSON" option. */
  maxDepth: number;
  includeImages: boolean;
  imageDpi: number;
}

/**
 * Dropdown button that lets the user download the source book.
 *
 * - "Original Format" writes the in-memory `File` to a Blob URL — no backend
 *   round-trip, the bytes never leave the browser.
 * - "as JSON" calls the backend extract endpoint with the host page's current
 *   Extraction Settings.
 */
export function DownloadBookButton({
  file,
  maxDepth,
  includeImages,
  imageDpi,
}: DownloadBookButtonProps) {
  const [open, setOpen] = useState(false);
  const [isDownloadingJson, setIsDownloadingJson] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const wrapperRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKey);
    };
  }, []);

  if (!file) return null;

  const handleDownloadOriginal = () => {
    const url = URL.createObjectURL(file);
    const a = document.createElement("a");
    a.href = url;
    a.download = file.name;
    a.click();
    URL.revokeObjectURL(url);
    setOpen(false);
  };

  const handleDownloadJson = async () => {
    setOpen(false);
    setIsDownloadingJson(true);
    setError(null);
    try {
      await downloadExtractedJson(file, { maxDepth, includeImages, imageDpi });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Download failed");
    } finally {
      setIsDownloadingJson(false);
    }
  };

  return (
    <div className="space-y-2">
      <div className="relative inline-block" ref={wrapperRef}>
        <button
          type="button"
          onClick={() => setOpen(!open)}
          disabled={isDownloadingJson}
          className="flex items-center gap-2 px-4 py-2 text-sm rounded-lg border border-[var(--border)] hover:bg-[var(--accent)] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {isDownloadingJson ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Download className="w-4 h-4" />
          )}
          Download Book
          <ChevronDown className="w-4 h-4" />
        </button>
        {open && (
          <div className="absolute left-0 mt-1 w-44 rounded-lg border border-[var(--border)] bg-[var(--background)] shadow-lg z-10 overflow-hidden">
            <button
              type="button"
              onClick={handleDownloadOriginal}
              className="w-full text-left px-3 py-2 text-sm hover:bg-[var(--accent)] transition-colors"
            >
              Original Format
            </button>
            <button
              type="button"
              onClick={handleDownloadJson}
              className="w-full text-left px-3 py-2 text-sm hover:bg-[var(--accent)] transition-colors"
            >
              as JSON
            </button>
          </div>
        )}
      </div>
      {error && (
        <p className="text-xs text-red-500">{error}</p>
      )}
    </div>
  );
}
