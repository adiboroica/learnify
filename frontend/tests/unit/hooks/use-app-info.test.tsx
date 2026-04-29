import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { render, waitFor } from "@testing-library/react";

import { useAppInfo, extensionsToAccept, extensionsToHint } from "@/hooks/use-app-info";

const DEFAULT_EXTRACT = [".pdf", ".epub", ".mobi", ".md"];

function Probe({ onInfo }: { onInfo: (extract: string[]) => void }) {
  const info = useAppInfo();
  onInfo(info.supported_types.extract_content);
  return null;
}

describe("useAppInfo", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("returns DEFAULT_INFO synchronously on first render", () => {
    // fetch never resolves — first render must already have defaults.
    global.fetch = vi.fn(() => new Promise<never>(() => {})) as unknown as typeof fetch;

    let captured: string[] | null = null;
    render(<Probe onInfo={(e) => { captured = e; }} />);

    expect(captured).toEqual(DEFAULT_EXTRACT);
  });

  it("falls back to defaults when fetch rejects", async () => {
    global.fetch = vi.fn().mockRejectedValue(new Error("network"));

    const seen: string[][] = [];
    render(<Probe onInfo={(e) => seen.push(e)} />);

    // Wait long enough for the rejected promise to settle.
    await waitFor(() => {
      // Hook never updates state on reject — state stays as defaults.
      expect(seen[seen.length - 1]).toEqual(DEFAULT_EXTRACT);
    });
  });

  it("updates state when fetch resolves with new info", async () => {
    const fetched = {
      supported_types: {
        extract_content: [".pdf"],
        extract_images: [".pdf"],
        generate_summary: [".pdf"],
        generate_quizzes: [".pdf"],
      },
    };
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(fetched),
    } as unknown as Response);

    const seen: string[][] = [];
    render(<Probe onInfo={(e) => seen.push(e)} />);

    await waitFor(() => {
      expect(seen[seen.length - 1]).toEqual([".pdf"]);
    });
  });
});

describe("extensionsToAccept", () => {
  it("joins extensions with commas for the input accept attribute", () => {
    expect(extensionsToAccept([".pdf", ".epub"])).toBe(".pdf,.epub");
  });
});

describe("extensionsToHint", () => {
  it("renders 'A, B, or C' for three or more", () => {
    expect(extensionsToHint([".pdf", ".epub", ".mobi"])).toBe("PDF, EPUB, or MOBI");
  });

  it("renders 'A or B' for two", () => {
    expect(extensionsToHint([".pdf", ".epub"])).toBe("PDF, or EPUB");
  });

  it("renders just the name for one", () => {
    expect(extensionsToHint([".pdf"])).toBe("PDF");
  });

  it("renders empty string for zero", () => {
    expect(extensionsToHint([])).toBe("");
  });
});
