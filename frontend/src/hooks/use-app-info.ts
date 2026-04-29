"use client";

import { useEffect, useState } from "react";
import { fetchInfo, type AppInfo } from "@/lib/api";

const DEFAULT_INFO: AppInfo = {
  supported_types: {
    extract_content: [".pdf", ".epub", ".mobi", ".md"],
    extract_images: [".pdf", ".epub", ".mobi"],
    generate_summary: [".pdf", ".epub", ".mobi", ".md"],
    generate_quizzes: [".pdf", ".epub", ".mobi", ".md"],
  },
};

/** Fetch app info from backend. Falls back to hardcoded defaults if unavailable. */
export function useAppInfo(): AppInfo {
  const [info, setInfo] = useState<AppInfo>(DEFAULT_INFO);

  useEffect(() => {
    fetchInfo().then(setInfo).catch(() => {});
  }, []);

  return info;
}

/** Convert extensions array to accept string and hint text. */
export function extensionsToAccept(extensions: string[]): string {
  return extensions.join(",");
}

export function extensionsToHint(extensions: string[]): string {
  const names = extensions.map((ext) => ext.replace(".", "").toUpperCase());
  if (names.length <= 1) return names[0] || "";
  return names.slice(0, -1).join(", ") + ", or " + names[names.length - 1];
}
