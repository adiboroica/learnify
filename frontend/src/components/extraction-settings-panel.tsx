"use client";

import { useState } from "react";
import { ChevronDown } from "lucide-react";

interface ExtractionSettingsPanelProps {
  maxDepth: number;
  onMaxDepthChange: (depth: number) => void;
  includeImages: boolean;
  onIncludeImagesChange: (include: boolean) => void;
  imageDpi: number;
  onImageDpiChange: (dpi: number) => void;
  /**
   * Whether the panel starts expanded.
   * `true` (default) on pages where these settings are the main control surface
   * (e.g. Extract Content). `false` on Generate pages where they're secondary
   * to the AI configuration / prompt.
   */
  defaultOpen?: boolean;
}

// Numeric depth + a short hint of what the level usually means in a book.
// Anything past Subchapters has no widely-shared name, so we keep numeric only.
const DEPTH_OPTIONS: { value: number; label: string }[] = [
  { value: 0, label: "0 (Whole Document)" },
  { value: 1, label: "1 (Chapters)" },
  { value: 2, label: "2 (Subchapters)" },
  { value: 3, label: "3" },
  { value: 4, label: "4" },
  { value: 5, label: "5" },
  { value: 6, label: "6" },
];

export function ExtractionSettingsPanel({
  maxDepth,
  onMaxDepthChange,
  includeImages,
  onIncludeImagesChange,
  imageDpi,
  onImageDpiChange,
  defaultOpen = true,
}: ExtractionSettingsPanelProps) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div className="p-4 border rounded-lg bg-[var(--muted)]">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="w-full flex items-center justify-between font-medium text-sm"
      >
        Extraction Settings
        <ChevronDown
          className={`w-4 h-4 transition-transform ${open ? "rotate-180" : ""}`}
        />
      </button>

      {open && (
        <div className="space-y-4 mt-4">
          <div className="space-y-1.5">
            <label className="text-xs text-[var(--muted-foreground)]">Depth</label>
            <select
              value={maxDepth}
              onChange={(e) => onMaxDepthChange(Number(e.target.value))}
              className="w-full px-3 py-2 rounded border border-[var(--border)] bg-[var(--background)] text-sm"
            >
              {DEPTH_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>

          <label className="flex items-center gap-2 text-sm cursor-pointer">
            <input
              type="checkbox"
              checked={includeImages}
              onChange={(e) => onIncludeImagesChange(e.target.checked)}
            />
            Include images (embed as base64 data URLs)
          </label>

          {includeImages && (
            <div className="space-y-1.5">
              <label className="text-xs text-[var(--muted-foreground)]">
                Image DPI ({imageDpi})
              </label>
              <input
                type="range"
                min={72}
                max={600}
                step={1}
                value={imageDpi}
                onChange={(e) => onImageDpiChange(Number(e.target.value))}
                className="w-full"
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
