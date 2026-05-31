import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

import { ModelSettingsPanel } from "@/components/model-settings-panel";
import { getDefaultModelParams, getProviderModels } from "@/lib/types/models";

const baseProps = {
  provider: "OpenAI" as const,
  onProviderChange: vi.fn(),
  model: "gpt-5.4-mini",
  onModelChange: vi.fn(),
  modelParams: '{"temperature": 0.5}',
  onModelParamsChange: vi.fn(),
};

// Labels in ModelSettingsPanel are not associated with inputs via htmlFor/id, so
// `getByLabelText` can't see them. Prefer role-based queries — there are two
// selects (provider, model). The depth slider lives in ExtractionSettingsPanel
// now and should not appear here.

describe("ModelSettingsPanel", () => {
  it("renders the provider and model controls (and no depth slider)", () => {
    render(<ModelSettingsPanel {...baseProps} />);
    expect(screen.getAllByRole("combobox")).toHaveLength(2);
    expect(screen.queryAllByRole("slider")).toHaveLength(0);
    expect(screen.queryByText(/Section Depth/i)).toBeNull();
  });

  it("shows 'Invalid JSON' when modelParams text doesn't parse", () => {
    render(<ModelSettingsPanel {...baseProps} modelParams="{not valid}" />);
    expect(screen.getByText(/Invalid JSON/i)).toBeDefined();
  });

  it("does not show an error when modelParams parses cleanly", () => {
    render(<ModelSettingsPanel {...baseProps} modelParams='{"a": 1}' />);
    expect(screen.queryByText(/Invalid JSON/i)).toBeNull();
  });

  it("changing provider resets model and modelParams to that provider's first model default", () => {
    const onProviderChange = vi.fn();
    const onModelChange = vi.fn();
    const onModelParamsChange = vi.fn();

    render(
      <ModelSettingsPanel
        {...baseProps}
        onProviderChange={onProviderChange}
        onModelChange={onModelChange}
        onModelParamsChange={onModelParamsChange}
      />,
    );

    const [providerSelect] = screen.getAllByRole("combobox");
    fireEvent.change(providerSelect, { target: { value: "Anthropic" } });

    const firstAnthropicModel = getProviderModels("Anthropic")[0];
    expect(onProviderChange).toHaveBeenCalledWith("Anthropic");
    expect(onModelChange).toHaveBeenCalledWith(firstAnthropicModel);
    expect(onModelParamsChange).toHaveBeenCalledWith(
      JSON.stringify(
        getDefaultModelParams("Anthropic", firstAnthropicModel),
        null,
        2,
      ),
    );
  });

  it("changing model resets modelParams to that model's default", () => {
    const onModelChange = vi.fn();
    const onModelParamsChange = vi.fn();

    render(
      <ModelSettingsPanel
        {...baseProps}
        onModelChange={onModelChange}
        onModelParamsChange={onModelParamsChange}
      />,
    );

    const [, modelSelect] = screen.getAllByRole("combobox");
    fireEvent.change(modelSelect, { target: { value: "gpt-5.5" } });

    expect(onModelChange).toHaveBeenCalledWith("gpt-5.5");
    expect(onModelParamsChange).toHaveBeenCalledWith(
      JSON.stringify(getDefaultModelParams("OpenAI", "gpt-5.5"), null, 2),
    );
  });

  it("Reset to Default re-stringifies the current model's defaults into the textarea", () => {
    const onModelParamsChange = vi.fn();
    render(
      <ModelSettingsPanel
        {...baseProps}
        modelParams='{"some": "edited", "params": true}'
        onModelParamsChange={onModelParamsChange}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: /Reset to Default/i }));
    expect(onModelParamsChange).toHaveBeenCalledWith(
      JSON.stringify(getDefaultModelParams("OpenAI", "gpt-5.4-mini"), null, 2),
    );
  });

  it("hides controls when defaultOpen is false; clicking the header reveals them", () => {
    render(<ModelSettingsPanel {...baseProps} defaultOpen={false} />);

    // Collapsed: no provider/model selects rendered yet.
    expect(screen.queryByRole("combobox")).toBeNull();

    // Expand by clicking the header (the toggle button reads "AI Model Settings").
    fireEvent.click(screen.getByRole("button", { name: /AI Model Settings/i }));

    expect(screen.getAllByRole("combobox")).toHaveLength(2);
  });
});
