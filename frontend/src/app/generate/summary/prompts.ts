/** Generate Summary prompt presets — co-located with the page. */

import bulletsMd from "./prompts/bullets.md";
import storyMd from "./prompts/story.md";

export interface PromptPreset {
  name: string;
  label: string;
  prompt: string;
}

export const SUMMARIZER_PRESETS: PromptPreset[] = [
  { name: "bullets", label: "Bullet Points", prompt: bulletsMd },
  { name: "story", label: "Narrative", prompt: storyMd },
  { name: "custom", label: "Custom", prompt: "" },
];
