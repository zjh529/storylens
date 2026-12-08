import { ChaptersScreen } from "@/components/chapters-screen";

export default async function ChaptersPage({ params }: { params: Promise<{ bookId: string }> }) {
  const { bookId } = await params;
  return <ChaptersScreen bookId={Number(bookId)} />;
}
