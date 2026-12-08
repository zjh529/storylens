import { BookOverview } from "@/components/book-overview";

export default async function BookOverviewPage({ params }: { params: Promise<{ bookId: string }> }) {
  const { bookId } = await params;
  return <BookOverview bookId={Number(bookId)} />;
}
