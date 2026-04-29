/** Client-side helper: extract a document via the backend and download the parsed JSON. */

import { extractDocument } from "@/lib/api";

export async function downloadExtractedJson(
  file: File,
  options: { maxDepth?: number; includeImages?: boolean; imageDpi?: number } = {}
) {
  const data = await extractDocument(file, options);
  const blob = new Blob([JSON.stringify(data, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${file.name.replace(/\.[^.]+$/, "")}.json`;
  a.click();
  URL.revokeObjectURL(url);
}
