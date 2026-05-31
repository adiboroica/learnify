import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

import { ResultViewer } from "@/components/result-viewer";
import type { ResultSection } from "@/lib/types/api";

const SAMPLE_RESULT = "## 1️⃣ Chapter 1\n\nSummary text.";

const SAMPLE_SECTION: ResultSection = {
  level: 0,
  title: "Doc Title",
  content: "*by Author*",
  children: [
    { level: 1, title: "Chapter 1", content: "Summary text.", children: [] },
  ],
};

describe("ResultViewer", () => {
  let createdObjectUrl = "";
  let downloadFilenames: string[] = [];

  beforeEach(() => {
    createdObjectUrl = "blob:result-view-test";
    downloadFilenames = [];
    vi.spyOn(URL, "createObjectURL").mockReturnValue(createdObjectUrl);
    vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});

    // Capture anchor.click() invocations.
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

  it("renders a single Download button by default", () => {
    render(<ResultViewer result={SAMPLE_RESULT} baseFilename="x_summary" />);
    const button = screen.getByRole("button", { name: /Download/i });
    expect(button).toBeDefined();
  });

  it("opens the dropdown on click and shows the Markdown option", () => {
    render(<ResultViewer result={SAMPLE_RESULT} baseFilename="x_summary" />);
    fireEvent.click(screen.getByRole("button", { name: /Download/i }));
    expect(screen.getByText("as Markdown")).toBeDefined();
  });

  it("does not show 'as JSON' when resultSection is missing", () => {
    render(<ResultViewer result={SAMPLE_RESULT} baseFilename="x_summary" />);
    fireEvent.click(screen.getByRole("button", { name: /Download/i }));
    expect(screen.queryByText("as JSON")).toBeNull();
  });

  it("shows 'as JSON' when resultSection is present", () => {
    render(
      <ResultViewer
        result={SAMPLE_RESULT}
        baseFilename="x_summary"
        resultSection={SAMPLE_SECTION}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Download/i }));
    expect(screen.getByText("as JSON")).toBeDefined();
  });

  it("clicking 'as Markdown' triggers a .md download", () => {
    render(
      <ResultViewer
        result={SAMPLE_RESULT}
        baseFilename="x_summary"
        resultSection={SAMPLE_SECTION}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Download/i }));
    fireEvent.click(screen.getByText("as Markdown"));
    expect(downloadFilenames).toEqual(["x_summary.md"]);
  });

  it("clicking 'as JSON' triggers a .json download", () => {
    render(
      <ResultViewer
        result={SAMPLE_RESULT}
        baseFilename="x_summary"
        resultSection={SAMPLE_SECTION}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Download/i }));
    fireEvent.click(screen.getByText("as JSON"));
    expect(downloadFilenames).toEqual(["x_summary.json"]);
  });

  it("closes the dropdown when clicking outside", () => {
    render(
      <div>
        <button data-testid="outside">outside</button>
        <ResultViewer result={SAMPLE_RESULT} baseFilename="x_summary" />
      </div>,
    );
    fireEvent.click(screen.getByRole("button", { name: /Download/i }));
    expect(screen.getByText("as Markdown")).toBeDefined();

    fireEvent.mouseDown(screen.getByTestId("outside"));
    expect(screen.queryByText("as Markdown")).toBeNull();
  });
});
