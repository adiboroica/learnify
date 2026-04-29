"use client";

import { useState, useEffect } from "react";
import { FileUpload } from "@/components/file-upload";
import { extractImages } from "@/lib/api";
import { useAppInfo, extensionsToAccept, extensionsToHint } from "@/hooks/use-app-info";
import { Download, Loader2 } from "lucide-react";

export default function ExtractImagesPage() {
  const appInfo = useAppInfo();
  const [file, setFile] = useState<File | null>(null);
  const [imageDpi, setImageDpi] = useState(300);
  const [isProcessing, setIsProcessing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  // Reset transient output whenever the user picks a new file (audit M6).
  useEffect(() => {
    setError(null);
    setDone(false);
  }, [file]);

  const handleExtract = async () => {
    if (!file) return;
    setIsProcessing(true);
    setError(null);
    setDone(false);

    try {
      const blob = await extractImages(file, { imageDpi });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${file.name.replace(/\.[^.]+$/, "")}_images.zip`;
      a.click();
      URL.revokeObjectURL(url);
      setDone(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "An error occurred");
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Extract Images</h1>
        <p className="text-[var(--muted-foreground)]">
          Pull all images from a document and download as a ZIP archive
        </p>
      </div>

      <div className="p-4 border rounded-lg bg-[var(--muted)] space-y-1.5">
        <label className="text-xs text-[var(--muted-foreground)]">
          Image DPI ({imageDpi})
        </label>
        <input
          type="range"
          min={72}
          max={600}
          step={1}
          value={imageDpi}
          onChange={(e) => setImageDpi(Number(e.target.value))}
          className="w-full"
        />
      </div>

      <FileUpload
        accept={extensionsToAccept(appInfo.supported_types.extract_images)}
        hint={extensionsToHint(appInfo.supported_types.extract_images)}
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
          <>
            <Download className="w-4 h-4" />
            Extract Images
          </>
        )}
      </button>

      {error && (
        <div className="p-4 rounded-lg bg-red-50 text-red-700 text-sm dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      {done && (
        <div className="space-y-4">
          <h2 className="text-lg font-semibold">Result</h2>
          <div className="p-4 rounded-lg bg-green-50 text-green-700 text-sm dark:bg-green-950 dark:text-green-300">
            Images extracted and downloaded successfully.
          </div>
        </div>
      )}
    </div>
  );
}
