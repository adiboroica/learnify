"use client";

import { useCallback, useRef, useState } from "react";
import { Upload } from "lucide-react";

interface FileUploadProps {
  accept?: string;
  hint?: string;
  onFileSelect: (file: File) => void;
  selectedFile: File | null;
}

export function FileUpload({ accept, hint, onFileSelect, selectedFile }: FileUploadProps) {
  const [isDragging, setIsDragging] = useState(false);
  // Counter pattern (audit L2): incremented on dragenter, decremented on
  // dragleave. Without this, dragging across child elements fires alternating
  // dragleave→dragenter pairs that flicker the highlight state.
  const dragCount = useRef(0);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      dragCount.current = 0;
      setIsDragging(false);
      const file = e.dataTransfer.files[0];
      if (file) onFileSelect(file);
    },
    [onFileSelect]
  );

  const handleChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (file) onFileSelect(file);
    },
    [onFileSelect]
  );

  return (
    <div
      onDragEnter={(e) => {
        e.preventDefault();
        dragCount.current += 1;
        setIsDragging(true);
      }}
      onDragOver={(e) => {
        e.preventDefault();
      }}
      onDragLeave={() => {
        dragCount.current = Math.max(0, dragCount.current - 1);
        if (dragCount.current === 0) setIsDragging(false);
      }}
      onDrop={handleDrop}
      className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
        isDragging
          ? "border-[var(--primary)] bg-[var(--accent)]"
          : "border-[var(--border)] hover:border-[var(--primary)]"
      }`}
    >
      <label className="cursor-pointer flex flex-col items-center gap-3">
        <Upload className="w-8 h-8 text-[var(--muted-foreground)]" />
        {selectedFile ? (
          <div>
            <p className="font-medium">{selectedFile.name}</p>
            <p className="text-sm text-[var(--muted-foreground)]">
              {(selectedFile.size / 1024).toFixed(1)} KB
            </p>
          </div>
        ) : (
          <div>
            <p className="font-medium">Drop a file here or click to upload</p>
            <p className="text-sm text-[var(--muted-foreground)]">
              {hint || "PDF, EPUB, MOBI, or Markdown"}
            </p>
          </div>
        )}
        <input
          type="file"
          accept={accept || ".pdf,.epub,.mobi,.md"}
          onChange={handleChange}
          className="hidden"
        />
      </label>
    </div>
  );
}
