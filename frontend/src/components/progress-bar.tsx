"use client";

interface ProgressBarProps {
  current: number;
  total: number;
  message: string;
}

export function ProgressBar({ current, total, message }: ProgressBarProps) {
  // Clamp at 100% — `current` can briefly exceed `total` due to SSE event drift.
  const progress = total > 0 ? Math.min((current / total) * 100, 100) : 0;

  return (
    <div className="space-y-2">
      <div className="flex justify-between text-sm">
        <span className="text-[var(--muted-foreground)]">{message}</span>
        <span className="font-medium">
          {current}/{total}
        </span>
      </div>
      <div className="h-2 bg-[var(--muted)] rounded-full overflow-hidden">
        <div
          className="h-full bg-[var(--primary)] rounded-full transition-all duration-300"
          style={{ width: `${progress}%` }}
        />
      </div>
    </div>
  );
}
