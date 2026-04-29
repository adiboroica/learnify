import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

import { FileUpload } from "@/components/file-upload";

describe("FileUpload", () => {
  it("renders the default hint when none is provided", () => {
    render(<FileUpload onFileSelect={vi.fn()} selectedFile={null} />);
    expect(screen.getByText(/Drop a file here/i)).toBeDefined();
    expect(screen.getByText(/PDF, EPUB, MOBI, or Markdown/i)).toBeDefined();
  });

  it("renders the custom hint when one is provided", () => {
    render(
      <FileUpload onFileSelect={vi.fn()} selectedFile={null} hint="Drop your PDF" />,
    );
    expect(screen.getByText("Drop your PDF")).toBeDefined();
  });

  it("shows the selected file name and size", () => {
    const file = new File(["x".repeat(2048)], "lecture.pdf", {
      type: "application/pdf",
    });
    render(<FileUpload onFileSelect={vi.fn()} selectedFile={file} />);
    expect(screen.getByText("lecture.pdf")).toBeDefined();
    expect(screen.getByText(/2\.0 KB/)).toBeDefined();
  });

  it("calls onFileSelect when a file is chosen via the input", () => {
    const onFileSelect = vi.fn();
    const { container } = render(
      <FileUpload onFileSelect={onFileSelect} selectedFile={null} />,
    );

    const file = new File(["hello"], "hello.md", { type: "text/markdown" });
    const input = container.querySelector("input[type=file]") as HTMLInputElement;
    fireEvent.change(input, { target: { files: [file] } });

    expect(onFileSelect).toHaveBeenCalledTimes(1);
    expect(onFileSelect.mock.calls[0][0].name).toBe("hello.md");
  });

  it("calls onFileSelect when a file is dropped", () => {
    const onFileSelect = vi.fn();
    const { container } = render(
      <FileUpload onFileSelect={onFileSelect} selectedFile={null} />,
    );

    const file = new File(["hi"], "drop.md", { type: "text/markdown" });
    const dropZone = container.firstChild as HTMLElement;

    fireEvent.drop(dropZone, {
      dataTransfer: {
        files: [file],
      },
    });

    expect(onFileSelect).toHaveBeenCalledTimes(1);
    expect(onFileSelect.mock.calls[0][0].name).toBe("drop.md");
  });

  it("applies the accept attribute when provided", () => {
    const { container } = render(
      <FileUpload
        onFileSelect={vi.fn()}
        selectedFile={null}
        accept=".pdf,.epub"
      />,
    );
    const input = container.querySelector("input[type=file]") as HTMLInputElement;
    expect(input.accept).toBe(".pdf,.epub");
  });
});
