import { CharactersScreen } from "@/components/characters-screen";

export default async function CharactersPage({ params }: { params: Promise<{ bookId: string }> }) {
  const { bookId } = await params;
  return <CharactersScreen bookId={Number(bookId)} />;
}
