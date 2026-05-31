"use client";

import { useState, useEffect } from "react";
import { FileUpload } from "@/components/file-upload";
import { DownloadBookButton } from "@/components/download-book-button";
import { ExtractionSettingsPanel } from "@/components/extraction-settings-panel";
import { ModelSettingsPanel } from "@/components/model-settings-panel";
import { ProcessingPanel } from "@/components/processing-panel";
import { ResultViewer } from "@/components/result-viewer";
import { SUMMARIZER_PRESETS } from "./prompts";
import { getDefaultModelParams } from "@/lib/types/models";
import { useAppInfo, extensionsToAccept, extensionsToHint } from "@/hooks/use-app-info";
import { useGenerationJob } from "@/hooks/use-generation-job";
import type { AIProvider } from "@/lib/types/models";

const INITIAL_PROVIDER = "OpenAI" satisfies AIProvider;
const INITIAL_MODEL = "gpt-5.4-nano";

export default function GenerateSummaryPage() {
  const appInfo = useAppInfo();
  const [file, setFile] = useState<File | null>(null);
  const [provider, setProvider] = useState<AIProvider>(INITIAL_PROVIDER);
  const [model, setModel] = useState(INITIAL_MODEL);
  const [maxDepth, setMaxDepth] = useState(1);
  const [includeImages, setIncludeImages] = useState(true);
  const [imageDpi, setImageDpi] = useState(300);
  const [modelParams, setModelParams] = useState(
    JSON.stringify(getDefaultModelParams(INITIAL_PROVIDER, INITIAL_MODEL), null, 2)
  );
  const [selectedPreset, setSelectedPreset] = useState(SUMMARIZER_PRESETS[0].name);
  const [prompt, setPrompt] = useState(SUMMARIZER_PRESETS[0].prompt);
  const [customPrompt, setCustomPrompt] = useState("");
  const [paramsParseError, setParamsParseError] = useState<string | null>(null);

  const job = useGenerationJob("summary");

  // Reset transient output whenever the user picks a new file.
  useEffect(() => {
    job.clearOutput();
    setParamsParseError(null);
    // Intentionally exclude `job` from deps — the hook's identity is
    // stable across renders (callbacks are memoised) but listing it
    // would make the lint rule push us toward over-zealous resets.
    // eslint-disable-next-line react-hooks/exhaustive-deps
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
      setParamsParseError("Invalid JSON in model parameters");
      return;
    }
    setParamsParseError(null);
    await job.startJob({
      file,
      model,
      prompt,
      maxDepth,
      includeImages,
      imageDpi,
      modelParams: params,
    });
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

      {job.isProcessing ? (
        <button
          onClick={() => job.cancelJob()}
          className="w-full py-2.5 rounded-lg bg-red-600 text-white font-medium text-sm hover:bg-red-700 transition-colors"
        >
          Cancel
        </button>
      ) : (
        <button
          onClick={handleProcess}
          disabled={!file || !prompt.trim()}
          className="w-full py-2.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-medium text-sm disabled:opacity-50 disabled:cursor-not-allowed hover:opacity-90 transition-opacity"
        >
          Generate Summary
        </button>
      )}

      <ProcessingPanel
        isProcessing={job.isProcessing}
        progress={job.progress}
        sectionErrors={job.sectionErrors}
        sectionErrorLabel="failed to summarize"
      />

      {(paramsParseError || job.error) && (
        <div className="p-4 rounded-lg bg-red-50 text-red-700 text-sm dark:bg-red-950 dark:text-red-300">
          {paramsParseError || job.error}
        </div>
      )}

      {job.result && (
        <ResultViewer
          result={job.result}
          baseFilename={
            job.baseFilename ||
            (file ? `${file.name.replace(/\.[^.]+$/, "")}_summary` : "summary")
          }
          resultSection={job.resultSection ?? undefined}
        />
      )}
    </div>
  );
}
