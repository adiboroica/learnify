"use client";

import { useState, useEffect } from "react";
import { FileUpload } from "@/components/file-upload";
import { DownloadBookButton } from "@/components/download-book-button";
import { ExtractionSettingsPanel } from "@/components/extraction-settings-panel";
import { ModelSettingsPanel } from "@/components/model-settings-panel";
import { ProcessingPanel } from "@/components/processing-panel";
import { ResultViewer } from "@/components/result-viewer";
import { streamProcess } from "@/lib/api";
import { parseSSE } from "@/lib/sse";
import { SUMMARIZER_PRESETS } from "./prompts";
import { DEFAULT_MODEL_PARAMS } from "@/lib/types";
import { useAppInfo, extensionsToAccept, extensionsToHint } from "@/hooks/use-app-info";
import type { AIProvider, ProgressUpdate, ResultSection } from "@/lib/types";

export default function GenerateSummaryPage() {
  const appInfo = useAppInfo();
  const [file, setFile] = useState<File | null>(null);
  const [provider, setProvider] = useState<AIProvider>("OpenAI");
  const [model, setModel] = useState("gpt-5.4-mini");
  const [maxDepth, setMaxDepth] = useState(1);
  const [includeImages, setIncludeImages] = useState(true);
  const [imageDpi, setImageDpi] = useState(300);
  const [modelParams, setModelParams] = useState(
    JSON.stringify(DEFAULT_MODEL_PARAMS.OpenAI, null, 2)
  );
  const [selectedPreset, setSelectedPreset] = useState(SUMMARIZER_PRESETS[0].name);
  const [prompt, setPrompt] = useState(SUMMARIZER_PRESETS[0].prompt);
  const [customPrompt, setCustomPrompt] = useState("");

  const [isProcessing, setIsProcessing] = useState(false);
  const [progress, setProgress] = useState<ProgressUpdate | null>(null);
  const [sectionErrors, setSectionErrors] = useState<string[]>([]);
  const [result, setResult] = useState<string | null>(null);
  const [resultSections, setResultSections] = useState<ResultSection[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Reset transient output whenever the user picks a new file.
  // Prevents the previous run's result from sticking around above the new upload.
  useEffect(() => {
    setResult(null);
    setResultSections(null);
    setError(null);
    setProgress(null);
    setSectionErrors([]);
  }, [file]);

  const handlePresetChange = (presetName: string) => {
    // Save current text if switching away from custom
    if (selectedPreset === "custom") {
      setCustomPrompt(prompt);
    }
    setSelectedPreset(presetName);
    if (presetName === "custom") {
      setPrompt(customPrompt);
    } else {
      const preset = SUMMARIZER_PRESETS.find((p) => p.name === presetName);
      if (preset) setPrompt(preset.prompt);
    }
  };

  const handleProcess = async () => {
    if (!file) return;

    let params: Record<string, unknown>;
    try {
      params = JSON.parse(modelParams);
    } catch {
      setError("Invalid JSON in model parameters");
      return;
    }

    setIsProcessing(true);
    setProgress(null);
    setResult(null);
    setResultSections(null);
    setError(null);
    setSectionErrors([]);

    // Local accumulator — `setSectionErrors` only schedules a re-render, so
    // reading `sectionErrors` inside the loop would always see the stale
    // empty array.
    const collectedSectionErrors: string[] = [];

    try {
      const { response } = streamProcess("generate/summary", file, {
        model,
        prompt,
        maxDepth,
        includeImages,
        imageDpi,
        modelParams: params,
      });

      const res = await response;
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Request failed");
      }

      for await (const update of parseSSE(res)) {
        setProgress(update);
        // The backend reports per-section failures as `processing` events
        // whose message starts with "Error summarizing section". Collect
        // them so we can surface a banner once the run completes.
        if (
          update.status === "processing" &&
          update.message.startsWith("Error summarizing section")
        ) {
          collectedSectionErrors.push(update.message);
          setSectionErrors([...collectedSectionErrors]);
        }
        if (update.status === "complete" && update.result) {
          setResult(update.result);
          if (update.result_sections) {
            setResultSections(update.result_sections);
          }
        }
        if (update.status === "error") {
          setError(update.message);
        }
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "An error occurred");
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Generate Summary</h1>
        <p className="text-[var(--muted-foreground)]">
          Generate summaries from your documents
        </p>
      </div>

      <ExtractionSettingsPanel
        maxDepth={maxDepth}
        onMaxDepthChange={setMaxDepth}
        includeImages={includeImages}
        onIncludeImagesChange={setIncludeImages}
        imageDpi={imageDpi}
        onImageDpiChange={setImageDpi}
        defaultOpen={false}
      />

      <FileUpload
        accept={extensionsToAccept(appInfo.supported_types.generate_summary)}
        hint={extensionsToHint(appInfo.supported_types.generate_summary)}
        onFileSelect={setFile}
        selectedFile={file}
      />

      <DownloadBookButton
        file={file}
        maxDepth={maxDepth}
        includeImages={includeImages}
        imageDpi={imageDpi}
      />

      <ModelSettingsPanel
        provider={provider}
        onProviderChange={setProvider}
        model={model}
        onModelChange={setModel}
        modelParams={modelParams}
        onModelParamsChange={setModelParams}
        defaultOpen={false}
      />

      <div className="space-y-3">
        <div className="flex items-center gap-3">
          <label className="text-xs text-[var(--muted-foreground)]">Prompt Style</label>
          <div className="flex gap-1.5">
            {SUMMARIZER_PRESETS.map((preset) => (
              <button
                key={preset.name}
                onClick={() => handlePresetChange(preset.name)}
                className={`px-3 py-1 rounded text-xs transition-colors ${
                  selectedPreset === preset.name
                    ? "bg-[var(--primary)] text-[var(--primary-foreground)]"
                    : "bg-[var(--accent)] hover:bg-[var(--border)]"
                }`}
              >
                {preset.label}
              </button>
            ))}
          </div>
        </div>
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          readOnly={selectedPreset !== "custom"}
          rows={6}
          className={`w-full px-3 py-2 rounded border border-[var(--border)] bg-[var(--background)] text-sm resize-y font-mono ${
            selectedPreset !== "custom" ? "opacity-60 cursor-not-allowed" : ""
          }`}
        />
      </div>

      <button
        onClick={handleProcess}
        disabled={!file || isProcessing || !prompt.trim()}
        className="w-full py-2.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-medium text-sm disabled:opacity-50 disabled:cursor-not-allowed hover:opacity-90 transition-opacity"
      >
        {isProcessing ? "Processing..." : "Generate Summary"}
      </button>

      <ProcessingPanel
        isProcessing={isProcessing}
        progress={progress}
        sectionErrors={sectionErrors}
        sectionErrorLabel="failed to summarize"
      />

      {error && (
        <div className="p-4 rounded-lg bg-red-50 text-red-700 text-sm dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      {result && (
        <ResultViewer
          result={result}
          baseFilename={`${file?.name.replace(/\.[^.]+$/, "")}_summary`}
          resultSections={resultSections ?? undefined}
        />
      )}
    </div>
  );
}
