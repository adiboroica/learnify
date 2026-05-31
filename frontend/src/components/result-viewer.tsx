"use client";

import { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import { Download, ChevronDown } from "lucide-react";
import type { ResultSection } from "@/lib/types/api";

interface ResultViewerProps {
  result: string;
  baseFilename: string;
  /** Doc-title-rooted result tree. When present, exposes the
   *  "as JSON" download option. */
  resultSection?: ResultSection;
}

export function ResultViewer({
  result,
  baseFilename,
  resultSection,
}: ResultViewerProps) {
  const [open, setOpen] = useState(false);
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

  const triggerDownload = (blob: Blob, filename: string) => {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadMd = () => {
    triggerDownload(
      new Blob([result], { type: "text/markdown" }),
      `${baseFilename}.md`,
    );
    setOpen(false);
  };

  const handleDownloadJson = () => {
    if (!resultSection) return;
    triggerDownload(
      new Blob([JSON.stringify(resultSection, null, 2)], {
        type: "application/json",
      }),
      `${baseFilename}.json`,
    );
    setOpen(false);
  };

  const hasJson = !!resultSection;

  return (
    <div className="space-y-4">
      <div className="flex justify-between items-center">
        <h2 className="text-lg font-semibold">Result</h2>
        <div className="relative" ref={wrapperRef}>
          <button
            onClick={() => setOpen(!open)}
            className="flex items-center gap-2 px-4 py-2 text-sm rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90 transition-opacity"
          >
            <Download className="w-4 h-4" />
            Download
            <ChevronDown className="w-4 h-4" />
          </button>
          {open && (
            <div className="absolute right-0 mt-1 w-44 rounded-lg border border-[var(--border)] bg-[var(--background)] shadow-lg z-10 overflow-hidden">
              <button
                onClick={handleDownloadMd}
                className="w-full text-left px-3 py-2 text-sm hover:bg-[var(--accent)] transition-colors"
              >
                as Markdown
              </button>
              {hasJson && (
                <button
                  onClick={handleDownloadJson}
                  className="w-full text-left px-3 py-2 text-sm hover:bg-[var(--accent)] transition-colors"
                >
                  as JSON
                </button>
              )}
            </div>
          )}
        </div>
      </div>
      <div className="prose prose-sm max-w-none border rounded-lg p-6 bg-[var(--muted)]">
        {/* Block <img> rendering — AI output may contain image references that
            could exfiltrate data via embedded URLs (audit M8). The result viewer
            is for text summaries/quizzes, not embedded images. */}
        <ReactMarkdown disallowedElements={["img"]}>{result}</ReactMarkdown>
      </div>
    </div>
  );
}
