import { GlobalTimeline } from "@/components/global-timeline";

export default async function TimelinePage({ params }: { params: Promise<{ bookId: string }> }) {
  const { bookId } = await params;
  return <GlobalTimeline bookId={Number(bookId)} />;
}
