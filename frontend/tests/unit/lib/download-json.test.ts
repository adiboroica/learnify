import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";

import { downloadExtractedJson } from "@/lib/download-json";

/**
 * Stub the global fetch + URL.createObjectURL/revokeObjectURL + an anchor
 * click so we can observe what downloadExtractedJson actually does.
 */
describe("downloadExtractedJson", () => {
  let createdObjectUrl = "";
  let revokedUrls: string[] = [];
  let createdAnchor: HTMLAnchorElement | null = null;
  let clickedHrefs: string[] = [];
  let clickedDownloads: string[] = [];

  beforeEach(() => {
    createdObjectUrl = "blob:fake-url-1";
    revokedUrls = [];
    createdAnchor = null;
    clickedHrefs = [];
    clickedDownloads = [];

    // Stub URL.createObjectURL / revokeObjectURL
    vi.spyOn(URL, "createObjectURL").mockReturnValue(createdObjectUrl);
    vi.spyOn(URL, "revokeObjectURL").mockImplementation((url: string) => {
      revokedUrls.push(url);
    });

    // Stub document.createElement('a') to capture click + props
    const realCreate = document.createElement.bind(document);
    vi.spyOn(document, "createElement").mockImplementation((tag: string) => {
      if (tag === "a") {
        const a = realCreate("a") as HTMLAnchorElement;
        const click = vi.fn(() => {
          clickedHrefs.push(a.href);
          clickedDownloads.push(a.download);
        });
        a.click = click;
        createdAnchor = a;
        return a;
      }
      return realCreate(tag);
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("calls /api/extract/content with the file via FormData and downloads JSON", async () => {
    const fakeResponse = {
      metadata: { title: "Book", author: null },
      sections: [{ level: 1, title: "Ch1", content: [], children: [] }],
    };
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(fakeResponse),
    } as unknown as Response);

    const file = new File(["hello"], "the-book.pdf", { type: "application/pdf" });
    await downloadExtractedJson(file, { maxDepth: 2, includeImages: false, imageDpi: 150 });

    // fetch was called with FormData
    expect(global.fetch).toHaveBeenCalledOnce();
    const [url, init] = (global.fetch as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(url).toMatch(/\/api\/extract\/content$/);
    expect(init.method).toBe("POST");
    expect(init.body).toBeInstanceOf(FormData);

    // anchor click occurred with the right filename
    expect(clickedHrefs).toEqual([createdObjectUrl]);
    expect(clickedDownloads).toEqual(["the-book.json"]);
  });

  it("revokes the object URL after triggering the download", async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ metadata: {}, sections: [] }),
    } as unknown as Response);

    const file = new File([""], "x.md");
    await downloadExtractedJson(file);

    expect(revokedUrls).toEqual([createdObjectUrl]);
  });

  it("strips the original extension and replaces with .json", async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ metadata: {}, sections: [] }),
    } as unknown as Response);

    const file = new File([""], "lecture.notes.epub");
    await downloadExtractedJson(file);

    expect(clickedDownloads[0]).toBe("lecture.notes.json");
  });
});
