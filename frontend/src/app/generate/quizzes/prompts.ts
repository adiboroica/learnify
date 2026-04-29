/** Generate Quizzes prompt presets — co-located with the page. */

import mcqMd from "./prompts/mcq.md";

export interface PromptPreset {
  name: string;
  label: string;
  prompt: string;
}

export const QUIZ_PRESETS: PromptPreset[] = [
  { name: "mcq", label: "Multiple Choice", prompt: mcqMd },
  { name: "custom", label: "Custom", prompt: "" },
];
