import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

import { ExtractionSettingsPanel } from "@/components/extraction-settings-panel";

const baseProps = {
  maxDepth: 1,
  onMaxDepthChange: vi.fn(),
  includeImages: true,
  onIncludeImagesChange: vi.fn(),
  imageDpi: 300,
  onImageDpiChange: vi.fn(),
};

describe("ExtractionSettingsPanel", () => {
  it("renders depth, include-images, and image-dpi controls when includeImages is on", () => {
    render(<ExtractionSettingsPanel {...baseProps} />);
    expect(screen.getByRole("combobox")).toBeDefined(); // depth select
    expect(screen.getByRole("checkbox")).toBeDefined(); // include images
    expect(screen.getByRole("slider")).toBeDefined(); // image dpi
  });

  it("hides the image-dpi slider when includeImages is false", () => {
    render(<ExtractionSettingsPanel {...baseProps} includeImages={false} />);
    expect(screen.queryByRole("slider")).toBeNull();
  });

  it("renders depth options labeled with both number and meaning", () => {
    render(<ExtractionSettingsPanel {...baseProps} />);
    // The first three carry meaningful labels — beyond that the labels are numeric.
    expect(screen.getByText("0 (Whole Document)")).toBeDefined();
    expect(screen.getByText("1 (Chapters)")).toBeDefined();
    expect(screen.getByText("2 (Subchapters)")).toBeDefined();
  });

  it("depth dropdown change fires onMaxDepthChange with a number", () => {
    const onMaxDepthChange = vi.fn();
    render(
      <ExtractionSettingsPanel {...baseProps} onMaxDepthChange={onMaxDepthChange} />,
    );

    fireEvent.change(screen.getByRole("combobox"), { target: { value: "2" } });
    expect(onMaxDepthChange).toHaveBeenCalledWith(2);
  });

  it("toggling the include-images checkbox fires onIncludeImagesChange", () => {
    const onIncludeImagesChange = vi.fn();
    render(
      <ExtractionSettingsPanel
        {...baseProps}
        onIncludeImagesChange={onIncludeImagesChange}
      />,
    );

    fireEvent.click(screen.getByRole("checkbox"));
    expect(onIncludeImagesChange).toHaveBeenCalledWith(false);
  });

  it("dpi slider change fires onImageDpiChange with a number", () => {
    const onImageDpiChange = vi.fn();
    render(
      <ExtractionSettingsPanel {...baseProps} onImageDpiChange={onImageDpiChange} />,
    );

    fireEvent.change(screen.getByRole("slider"), { target: { value: "150" } });
    expect(onImageDpiChange).toHaveBeenCalledWith(150);
  });

  it("hides controls when defaultOpen is false; clicking the header reveals them", () => {
    render(<ExtractionSettingsPanel {...baseProps} defaultOpen={false} />);

    // Collapsed: no controls rendered yet.
    expect(screen.queryByRole("combobox")).toBeNull();
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.queryByRole("slider")).toBeNull();

    // Expand by clicking the header (the toggle button reads "Extraction Settings").
    fireEvent.click(screen.getByRole("button", { name: /Extraction Settings/i }));

    expect(screen.getByRole("combobox")).toBeDefined();
    expect(screen.getByRole("checkbox")).toBeDefined();
    expect(screen.getByRole("slider")).toBeDefined();
  });
});
