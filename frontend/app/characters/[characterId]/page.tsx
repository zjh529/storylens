import { CharacterProfile } from "@/components/character-profile";

export default async function CharacterPage({ params }: { params: Promise<{ characterId: string }> }) {
  const { characterId } = await params;
  return <CharacterProfile characterId={Number(characterId)} />;
}
