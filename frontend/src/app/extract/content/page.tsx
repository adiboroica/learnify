"use client";

import { useState, useEffect } from "react";
import { FileUpload } from "@/components/file-upload";
import { ExtractionSettingsPanel } from "@/components/extraction-settings-panel";
import { extractDocument } from "@/lib/api";
import { useAppInfo, extensionsToAccept, extensionsToHint } from "@/hooks/use-app-info";
import { Download, Loader2 } from "lucide-react";
import type { ExtractResponse } from "@/lib/types/api";

export default function ExtractContentPage() {
  const appInfo = useAppInfo();
  const [file, setFile] = useState<File | null>(null);
  const [maxDepth, setMaxDepth] = useState(1);
  const [includeImages, setIncludeImages] = useState(true);
  const [imageDpi, setImageDpi] = useState(300);
  const [isProcessing, setIsProcessing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [extracted, setExtracted] = useState<ExtractResponse | null>(null);

  // Reset transient output whenever the user picks a new file (audit M7).
  // Also cleared on successful re-extract — see handleExtract.
  useEffect(() => {
    setError(null);
    setExtracted(null);
  }, [file]);

  const handleExtract = async () => {
    if (!file) return;
    setIsProcessing(true);
    setError(null);
    setExtracted(null);

    try {
      const data: ExtractResponse = await extractDocument(file, {
        maxDepth,
        includeImages,
        imageDpi,
      });
      setExtracted(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "An error occurred");
    } finally {
      setIsProcessing(false);
    }
  };

  const handleDownload = () => {
    if (!extracted || !file) return;
    const blob = new Blob([JSON.stringify(extracted, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${file.name.replace(/\.[^.]+$/, "")}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Extract Content</h1>
        <p className="text-[var(--muted-foreground)]">
          Parse a document into a nested JSON tree and download the result
        </p>
      </div>

      <ExtractionSettingsPanel
        maxDepth={maxDepth}
        onMaxDepthChange={setMaxDepth}
        includeImages={includeImages}
        onIncludeImagesChange={setIncludeImages}
        imageDpi={imageDpi}
        onImageDpiChange={setImageDpi}
      />

      <FileUpload
        accept={extensionsToAccept(appInfo.supported_types.extract_content)}
        hint={extensionsToHint(appInfo.supported_types.extract_content)}
        onFileSelect={setFile}
        selectedFile={file}
      />

      <button
        onClick={handleExtract}
        disabled={!file || isProcessing}
        className="w-full py-2.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-medium text-sm disabled:opacity-50 disabled:cursor-not-allowed hover:opacity-90 transition-opacity flex items-center justify-center gap-2"
      >
        {isProcessing ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" />
            Extracting...
          </>
        ) : (
          "Extract Content"
        )}
      </button>

      {error && (
        <div className="p-4 rounded-lg bg-red-50 text-red-700 text-sm dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      {extracted && (
        <div className="space-y-4">
          <h2 className="text-lg font-semibold">Result</h2>
          <div className="p-4 rounded-lg bg-green-50 text-green-700 text-sm dark:bg-green-950 dark:text-green-300">
            Extracted {extracted.sections.length} top-level section
            {extracted.sections.length === 1 ? "" : "s"}.
          </div>
          <button
            onClick={handleDownload}
            className="w-full py-2.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-medium text-sm hover:opacity-90 transition-opacity flex items-center justify-center gap-2"
          >
            <Download className="w-4 h-4" />
            Download JSON
          </button>
        </div>
      )}
    </div>
  );
}
