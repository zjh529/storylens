import { RelationshipGraphScreen } from "@/components/relationship-graph-screen";

export default async function RelationshipsPage({ params }: { params: Promise<{ bookId: string }> }) {
  const { bookId } = await params;
  return <RelationshipGraphScreen bookId={Number(bookId)} />;
}
