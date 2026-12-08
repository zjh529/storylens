import type { Metadata } from "next";
import { AppHeader } from "@/components/app-header";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "StoryLens — 长篇文学结构化阅读",
    template: "%s · StoryLens",
  },
  description: "将长篇小说拆解为章节、人物、事件、关系与可追溯证据。",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="zh-CN" className="h-full antialiased" data-scroll-behavior="smooth">
      <body className="min-h-full">
        <AppHeader />
        {children}
      </body>
    </html>
  );
}
