export type NovelStatus = "processing" | "ready" | "failed";
export type NarrativeScope = "frame" | "embedded" | "paratext";
export type RelationshipType =
  | "family"
  | "romantic"
  | "friend"
  | "enemy"
  | "colleague"
  | "other";

export interface BookSummary {
  id: number;
  title: string;
  author: string | null;
  description: string | null;
  status: NovelStatus;
  total_chapters: number;
  processed_chapters: number;
  created_at: string;
  updated_at: string;
}

export interface BookListResponse {
  items: BookSummary[];
  total: number;
}

export interface LLMUsageStats {
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  call_count: number;
}

export interface BookDetail extends BookSummary {
  source_filename: string;
  error_message: string | null;
  chapter_detection: "heading" | "fallback" | "epub_spine" | null;
  processing_warnings: string[];
  generated_summary: string | null;
  narrative_structure: NarrativeStructure;
  llm_usage: LLMUsageStats;
}

export interface BookStatusResponse {
  novel_id: number;
  status: NovelStatus;
  total_chapters: number;
  processed_chapters: number;
  error_message: string | null;
  chapter_detection: "heading" | "fallback" | "epub_spine" | null;
  processing_warnings: string[];
  llm_usage: LLMUsageStats;
}

export interface BookUploadResponse {
  novel_id: number;
  status: "processing";
}

export interface ChapterReference {
  id: number;
  chapter_number: number;
  title: string;
}

export interface ChapterSummary extends ChapterReference {
  novel_id: number;
  summary: string | null;
  event_count: number;
  narrative_segments: NarrativeSegment[];
  llm_usage: LLMUsageStats;
}

export interface ChapterListResponse {
  items: ChapterSummary[];
  total: number;
}

export interface ChapterDetail extends ChapterSummary {
  raw_text: string;
}

export interface CharacterReference {
  id: number;
  canonical_name: string;
  narrative_scope: NarrativeScope;
  narrative_work: string | null;
}

export interface CharacterSummary extends CharacterReference {
  novel_id: number;
  description: string | null;
  aliases: string[];
  first_appearance: ChapterReference | null;
  event_count: number;
}

export interface CharacterListResponse {
  items: CharacterSummary[];
  total: number;
}

export interface CharacterDetail extends CharacterSummary {
  relationship_count: number;
}

export interface EventDetail {
  id: number;
  novel_id: number;
  title: string;
  description: string;
  importance: number;
  evidence: string;
  source_start: number | null;
  source_end: number | null;
  chapter: ChapterReference;
  characters: CharacterReference[];
  narrative_scope: NarrativeScope;
  narrative_work: string | null;
}

export interface EventListResponse {
  items: EventDetail[];
  total: number;
}

export interface CharacterTimelineResponse {
  character: CharacterSummary;
  events: EventDetail[];
}

export interface RelationshipNode {
  id: number;
  label: string;
  description: string | null;
  aliases: string[];
  first_appearance_chapter_id: number | null;
  narrative_scope: NarrativeScope;
  narrative_work: string | null;
}

export interface RelationshipEdge {
  id: number;
  source: number;
  target: number;
  relationship_type: RelationshipType;
  description: string;
  chapter: ChapterReference;
  evidence: string | null;
  source_start: number | null;
  source_end: number | null;
  narrative_scope: NarrativeScope;
  narrative_work: string | null;
}

export interface RelationshipGraphResponse {
  nodes: RelationshipNode[];
  edges: RelationshipEdge[];
}

export interface NarrativeSegment {
  narrative_scope: NarrativeScope;
  narrative_work: string | null;
  summary: string;
}

export interface EmbeddedWorkSummary {
  title: string;
  summary: string;
  connection_to_frame: string;
}

export interface NarrativeStructure {
  overview?: string;
  frame_summary?: string;
  embedded_works?: EmbeddedWorkSummary[];
  structural_note?: string;
}
