import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";

import { DownloadBookButton } from "@/components/download-book-button";

const baseProps = {
  maxDepth: 1,
  includeImages: true,
  imageDpi: 300,
};

describe("DownloadBookButton", () => {
  let createdObjectUrl = "";
  let downloadFilenames: string[] = [];

  beforeEach(() => {
    createdObjectUrl = "blob:download-book-test";
    downloadFilenames = [];
    vi.spyOn(URL, "createObjectURL").mockReturnValue(createdObjectUrl);
    vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});

    const realCreate = document.createElement.bind(document);
    vi.spyOn(document, "createElement").mockImplementation((tag: string) => {
      if (tag === "a") {
        const a = realCreate("a") as HTMLAnchorElement;
        a.click = vi.fn(() => downloadFilenames.push(a.download));
        return a;
      }
      return realCreate(tag);
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders nothing when file is null", () => {
    const { container } = render(<DownloadBookButton {...baseProps} file={null} />);
    expect(container.firstChild).toBeNull();
  });

  it("renders the trigger button when file is provided", () => {
    const file = new File(["hello"], "the-book.pdf", { type: "application/pdf" });
    render(<DownloadBookButton {...baseProps} file={file} />);
    expect(screen.getByRole("button", { name: /Download Book/i })).toBeDefined();
  });

  it("opens the dropdown on click and shows both options", () => {
    const file = new File(["hello"], "the-book.pdf", { type: "application/pdf" });
    render(<DownloadBookButton {...baseProps} file={file} />);

    fireEvent.click(screen.getByRole("button", { name: /Download Book/i }));
    expect(screen.getByText("Original Format")).toBeDefined();
    expect(screen.getByText("as JSON")).toBeDefined();
  });

  it("'Original Format' downloads the in-memory file under its original name (no fetch)", () => {
    const fetchSpy = vi.fn();
    global.fetch = fetchSpy as unknown as typeof fetch;

    const file = new File(["hello"], "the-book.pdf", { type: "application/pdf" });
    render(<DownloadBookButton {...baseProps} file={file} />);

    fireEvent.click(screen.getByRole("button", { name: /Download Book/i }));
    fireEvent.click(screen.getByText("Original Format"));

    expect(downloadFilenames).toEqual(["the-book.pdf"]);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("'as JSON' POSTs to /api/extract/content with the page's extraction settings", async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ metadata: {}, sections: [] }),
    } as unknown as Response);

    const file = new File(["hello"], "the-book.pdf", { type: "application/pdf" });
    render(
      <DownloadBookButton
        file={file}
        maxDepth={2}
        includeImages={false}
        imageDpi={150}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: /Download Book/i }));
    fireEvent.click(screen.getByText("as JSON"));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalled();
    });

    const [url, init] = (global.fetch as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(url).toMatch(/\/api\/extract\/content$/);
    expect(init.body).toBeInstanceOf(FormData);
    const fd = init.body as FormData;
    expect(fd.get("max_depth")).toBe("2");
    expect(fd.get("include_images")).toBe("false");
    expect(fd.get("image_dpi")).toBe("150");
    expect(downloadFilenames).toEqual(["the-book.json"]);
  });

  it("closes the dropdown when clicking outside", () => {
    const file = new File(["hello"], "x.pdf");
    render(
      <div>
        <button data-testid="outside">outside</button>
        <DownloadBookButton {...baseProps} file={file} />
      </div>,
    );
    fireEvent.click(screen.getByRole("button", { name: /Download Book/i }));
    expect(screen.getByText("Original Format")).toBeDefined();

    fireEvent.mouseDown(screen.getByTestId("outside"));
    expect(screen.queryByText("Original Format")).toBeNull();
  });
});
