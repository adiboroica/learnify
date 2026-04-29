import type { Metadata } from "next";
import Link from "next/link";
import { FileText, Brain, HelpCircle, ImageIcon, FileJson } from "lucide-react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Learnify",
  description:
    "AI-powered toolkit that transforms documents into learning materials",
};

const NAV_ITEMS = [
  { href: "/extract/content", label: "Extract Content", icon: FileJson },
  { href: "/extract/images", label: "Extract Images", icon: ImageIcon },
  { href: "/generate/summary", label: "Generate Summary", icon: Brain },
  { href: "/generate/quizzes", label: "Generate Quizzes", icon: HelpCircle },
];

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen flex">
        <aside className="w-64 border-r border-[var(--border)] p-6 flex flex-col gap-8">
          <Link href="/" className="flex items-center gap-2 text-xl font-bold">
            <FileText className="w-6 h-6" />
            Learnify
          </Link>
          <nav className="flex flex-col gap-1">
            {NAV_ITEMS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-sm hover:bg-[var(--accent)] transition-colors"
              >
                <item.icon className="w-4 h-4" />
                {item.label}
              </Link>
            ))}
          </nav>
        </aside>
        <main className="flex-1 p-8 overflow-auto">{children}</main>
      </body>
    </html>
  );
}
