import { describe, it, expect } from "vitest";
import { render } from "@testing-library/react";

import { ProgressBar } from "@/components/progress-bar";

function getProgressInner(container: HTMLElement): HTMLElement {
  // Track is the outer .h-2 div; the inner bar is its first child.
  const track = container.querySelector(".bg-\\[var\\(--muted\\)\\].rounded-full");
  if (!track) throw new Error("progress track not found");
  return track.firstElementChild as HTMLElement;
}

describe("ProgressBar", () => {
  it("renders 0% width when total is zero", () => {
    const { container } = render(
      <ProgressBar current={0} total={0} message="starting" />,
    );
    const bar = getProgressInner(container);
    expect(bar.style.width).toBe("0%");
  });

  it("renders proportional width for normal progress", () => {
    const { container } = render(
      <ProgressBar current={5} total={10} message="halfway" />,
    );
    const bar = getProgressInner(container);
    expect(bar.style.width).toBe("50%");
  });

  it("clamps width at 100% when current exceeds total (regression for SSE drift)", () => {
    const { container } = render(
      <ProgressBar current={15} total={10} message="overflow" />,
    );
    const bar = getProgressInner(container);
    expect(bar.style.width).toBe("100%");
  });

  it("renders the message and the current/total label", () => {
    const { getByText } = render(
      <ProgressBar current={3} total={10} message="processing chunk 3" />,
    );
    expect(getByText("processing chunk 3")).toBeDefined();
    expect(getByText("3/10")).toBeDefined();
  });
});
