import { Brain, HelpCircle, ImageIcon, FileText, FileJson } from "lucide-react";
import Link from "next/link";

const TOOLS = [
  {
    href: "/extract/content",
    icon: FileJson,
    title: "Extract Content",
    description: "Download the parsed structure of a document as JSON",
  },
  {
    href: "/extract/images",
    icon: ImageIcon,
    title: "Extract Images",
    description: "Pull all images from a document as a ZIP archive",
  },
  {
    href: "/generate/summary",
    icon: Brain,
    title: "Generate Summary",
    description: "Generate summaries from your documents",
  },
  {
    href: "/generate/quizzes",
    icon: HelpCircle,
    title: "Generate Quizzes",
    description: "Create quiz questions to test comprehension",
  },
];

export default function Home() {
  return (
    <div className="max-w-3xl space-y-8">
      <div>
        <h1 className="text-3xl font-bold">Learnify</h1>
        <p className="text-[var(--muted-foreground)] mt-2">
          Transform documents into learning materials — summaries, quizzes, and
          more.
        </p>
      </div>

      <div className="grid gap-4">
        {TOOLS.map((tool) => (
          <Link
            key={tool.href}
            href={tool.href}
            className="flex items-start gap-4 p-5 rounded-lg border border-[var(--border)] hover:bg-[var(--accent)] transition-colors"
          >
            <tool.icon className="w-6 h-6 mt-0.5 shrink-0" />
            <div>
              <h2 className="font-semibold">{tool.title}</h2>
              <p className="text-sm text-[var(--muted-foreground)]">
                {tool.description}
              </p>
            </div>
          </Link>
        ))}
      </div>

      <div className="p-4 rounded-lg bg-[var(--muted)] text-sm">
        <p className="font-medium mb-1">Supported formats</p>
        <p className="text-[var(--muted-foreground)]">
          PDF, EPUB, MOBI, and Markdown files.
        </p>
      </div>
    </div>
  );
}
