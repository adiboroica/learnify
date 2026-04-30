import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";

import { ProcessingPanel } from "@/components/processing-panel";

const baseProps = {
  isProcessing: false,
  progress: null,
  sectionErrors: [],
  sectionErrorLabel: "failed to summarize",
};

describe("ProcessingPanel", () => {
  describe("loading-bar visibility (regression: no-loading-bar bug)", () => {
    it("renders the ProgressBar the moment isProcessing flips on, even with null progress", () => {
      render(<ProcessingPanel {...baseProps} isProcessing={true} progress={null} />);
      // ProgressBar's distinctive `current/total` badge — `0/0` while waiting
      // for the first SSE event.
      expect(screen.getByText("0/0")).toBeDefined();
    });

    it("uses the default 'Processing your document…' message when progress is null", () => {
      render(<ProcessingPanel {...baseProps} isProcessing={true} progress={null} />);
      expect(screen.getByText(/Processing your document/i)).toBeDefined();
    });

    it("renders no ProgressBar when isProcessing is false", () => {
      render(<ProcessingPanel {...baseProps} isProcessing={false} progress={null} />);
      expect(screen.queryByText(/Processing your document/i)).toBeNull();
      expect(screen.queryByText("0/0")).toBeNull();
    });

    it("uses progress.message and progress.current/total when an SSE event has arrived", () => {
      render(
        <ProcessingPanel
          {...baseProps}
          isProcessing={true}
          progress={{
            status: "processing",
            message: "Summarizing section 3/12: Link Layer",
            current: 3,
            total: 12,
          }}
        />,
      );
      expect(screen.getByText("Summarizing section 3/12: Link Layer")).toBeDefined();
      expect(screen.getByText("3/12")).toBeDefined();
      expect(screen.queryByText(/Processing your document/i)).toBeNull();
    });
  });

  describe("section-errors banner (regression: no-error-display bug)", () => {
    it("does not render the banner while isProcessing is true (bar carries the live message)", () => {
      render(
        <ProcessingPanel
          {...baseProps}
          isProcessing={true}
          sectionErrors={["Error summarizing section 1: boom"]}
        />,
      );
      expect(screen.queryByText(/failed to summarize/i)).toBeNull();
    });

    it("renders the banner only after isProcessing flips off and at least one error was collected", () => {
      render(
        <ProcessingPanel
          {...baseProps}
          isProcessing={false}
          sectionErrors={[
            "Error summarizing section 1: boom",
            "Error summarizing section 2: kaput",
          ]}
        />,
      );
      expect(screen.getByText(/2 sections failed to summarize/i)).toBeDefined();
      expect(screen.getByText(/Error summarizing section 1: boom/i)).toBeDefined();
      expect(screen.getByText(/Error summarizing section 2: kaput/i)).toBeDefined();
    });

    it("renders nothing when there are no section errors", () => {
      const { container } = render(
        <ProcessingPanel {...baseProps} isProcessing={false} sectionErrors={[]} />,
      );
      expect(container.firstChild).toBeNull();
    });

    it("uses the singular noun when exactly one section failed", () => {
      render(
        <ProcessingPanel
          {...baseProps}
          isProcessing={false}
          sectionErrors={["Error summarizing section 1: boom"]}
        />,
      );
      expect(screen.getByText(/^1 section failed to summarize$/i)).toBeDefined();
    });

    it("respects the sectionErrorLabel prop (e.g. quizzes-page copy)", () => {
      render(
        <ProcessingPanel
          {...baseProps}
          isProcessing={false}
          sectionErrors={["Error generating quiz for section 1: boom"]}
          sectionErrorLabel="failed to generate quizzes"
        />,
      );
      expect(screen.getByText(/1 section failed to generate quizzes/i)).toBeDefined();
    });
  });

  describe("cancelled banner", () => {
    it("renders the cancelled message after the run is over", () => {
      render(
        <ProcessingPanel
          {...baseProps}
          isProcessing={false}
          progress={{
            status: "cancelled",
            message: "Cancelled at section 3/10",
            current: 3,
            total: 10,
            result: "partial markdown",
          }}
        />,
      );
      expect(screen.getByText(/Cancelled at section 3\/10/i)).toBeDefined();
      expect(screen.getByText(/partial result below/i)).toBeDefined();
    });

    it("suppresses the section-errors banner when cancelled (cancellation message owns the panel)", () => {
      // Section-errors that piled up before cancel shouldn't double-render
      // alongside the cancelled banner.
      render(
        <ProcessingPanel
          {...baseProps}
          isProcessing={false}
          progress={{
            status: "cancelled",
            message: "Cancelled at section 2/5",
            result: "partial",
          }}
          sectionErrors={["Error summarizing section 1: boom"]}
        />,
      );
      expect(screen.getByText(/Cancelled at section 2\/5/i)).toBeDefined();
      expect(screen.queryByText(/section failed to summarize/i)).toBeNull();
    });

    it("omits the partial-result tail if no result is attached", () => {
      // Edge case: cancel before any section finished.
      render(
        <ProcessingPanel
          {...baseProps}
          isProcessing={false}
          progress={{
            status: "cancelled",
            message: "Cancelled before any progress",
          }}
        />,
      );
      expect(screen.getByText(/Cancelled before any progress/i)).toBeDefined();
      expect(screen.queryByText(/partial result below/i)).toBeNull();
    });
  });
});
