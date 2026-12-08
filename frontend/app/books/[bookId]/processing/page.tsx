import { ProcessingScreen } from "@/components/processing-screen";

export default async function ProcessingPage({ params }: { params: Promise<{ bookId: string }> }) {
  const { bookId } = await params;
  return <ProcessingScreen bookId={Number(bookId)} />;
}
