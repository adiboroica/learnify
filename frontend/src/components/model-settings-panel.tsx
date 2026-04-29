"use client";

import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { AIProvider, MODELS_BY_PROVIDER, DEFAULT_MODEL_PARAMS, PROVIDERS } from "@/lib/types";

interface ModelSettingsPanelProps {
  provider: AIProvider;
  onProviderChange: (provider: AIProvider) => void;
  model: string;
  onModelChange: (model: string) => void;
  modelParams: string;
  onModelParamsChange: (params: string) => void;
  /**
   * Whether the panel starts expanded. Generate pages pass `false` to keep
   * the page compact; users expand to tweak.
   */
  defaultOpen?: boolean;
}

export function ModelSettingsPanel({
  provider,
  onProviderChange,
  model,
  onModelChange,
  modelParams,
  onModelParamsChange,
  defaultOpen = true,
}: ModelSettingsPanelProps) {
  const [open, setOpen] = useState(defaultOpen);
  const models = MODELS_BY_PROVIDER[provider];

  const handleProviderChange = (newProvider: AIProvider) => {
    onProviderChange(newProvider);
    onModelChange(MODELS_BY_PROVIDER[newProvider][0]);
    // Provider switch resets the JSON because the param shape differs per
    // provider. Within a single provider, the user can still revert with
    // the Reset to Default button below.
    onModelParamsChange(JSON.stringify(DEFAULT_MODEL_PARAMS[newProvider], null, 2));
  };

  const handleResetParams = () => {
    onModelParamsChange(JSON.stringify(DEFAULT_MODEL_PARAMS[provider], null, 2));
  };

  let paramsError: string | null = null;
  try {
    JSON.parse(modelParams);
  } catch {
    paramsError = "Invalid JSON";
  }

  return (
    <div className="p-4 border rounded-lg bg-[var(--muted)]">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="w-full flex items-center justify-between font-medium text-sm"
      >
        AI Model Settings
        <ChevronDown
          className={`w-4 h-4 transition-transform ${open ? "rotate-180" : ""}`}
        />
      </button>

      {open && (
        <div className="space-y-4 mt-4">
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <label className="text-xs text-[var(--muted-foreground)]">Provider</label>
              <select
                value={provider}
                onChange={(e) => handleProviderChange(e.target.value as AIProvider)}
                className="w-full px-3 py-1.5 rounded border border-[var(--border)] bg-[var(--background)] text-sm"
              >
                {PROVIDERS.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs text-[var(--muted-foreground)]">Model</label>
              <select
                value={model}
                onChange={(e) => onModelChange(e.target.value)}
                className="w-full px-3 py-1.5 rounded border border-[var(--border)] bg-[var(--background)] text-sm"
              >
                {models.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="text-xs text-[var(--muted-foreground)]">
                Model Parameters (JSON)
              </label>
              <button
                type="button"
                onClick={handleResetParams}
                className="text-xs text-[var(--muted-foreground)] underline hover:text-[var(--foreground)] transition-colors"
              >
                Reset to Default
              </button>
            </div>
            <textarea
              value={modelParams}
              onChange={(e) => onModelParamsChange(e.target.value)}
              rows={3}
              className={`w-full px-3 py-2 rounded border bg-[var(--background)] text-sm font-mono resize-y ${
                paramsError ? "border-red-500" : "border-[var(--border)]"
              }`}
            />
            {paramsError && (
              <p className="text-xs text-red-500">{paramsError}</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
