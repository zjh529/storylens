import { ChapterReader } from "@/components/chapter-reader";

export default async function ChapterPage({
  params,
}: {
  params: Promise<{ bookId: string; chapterId: string }>;
}) {
  const { bookId, chapterId } = await params;
  return <ChapterReader bookId={Number(bookId)} chapterId={Number(chapterId)} />;
}
