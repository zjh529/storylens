import type { ReactNode } from "react";
import { BookWorkspace } from "@/components/book-workspace";

export default async function BookLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ bookId: string }>;
}) {
  const { bookId } = await params;
  return <BookWorkspace bookId={Number(bookId)}>{children}</BookWorkspace>;
}
