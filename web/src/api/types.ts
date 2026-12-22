/**
 * The names the app uses for what the server sends.
 *
 * Everything comes from `schema.ts`, which is generated from the server's OpenAPI document
 * (`npm run types`). Screens import from here, never from the generated file.
 */

import type { components } from "./schema";

type Schemas = components["schemas"];

/* Where knowledge comes from */
export type Basis = Schemas["Basis"];
export type SourceRef = Schemas["SourceRef"];
export type Evidence = Schemas["Evidence"];
/** A value together with how we know it. The schema has one copy of this per value type. */
export type Attributed<T> = Omit<Schemas["Attributed_str_"], "value"> & { value: T };

/* The book */
export type BookMetadata = Schemas["BookMetadata"];
export type Chapter = Schemas["Chapter"];
export type Paragraph = Schemas["Paragraph"];
export type Omission = Schemas["Omission"];
export type OmissionReason = Schemas["OmissionReason"];
export type IngestOptions = Partial<Schemas["IngestOptions"]>;
export type CatalogueEntry = Schemas["CatalogueEntry"];

/* The cast */
export type Gender = Schemas["Gender"];
export type Timbre = Schemas["Timbre"];
export type VoiceDesign = Schemas["VoiceDesign"];
export type EngineVoice = Schemas["EngineVoice"];
export type VoicePhase = Schemas["VoicePhase"];
export type Trait = Schemas["Trait"];
export type Character = Schemas["Character"];
export type CharacterRole = Schemas["CharacterRole"];
export type Cast = Schemas["Cast"];
export type MergeAction = Schemas["MergeAction"];
export type MergeReport = Schemas["MergeReport"];
export type AuditionRequest = Partial<Schemas["AuditionRequest"]>;
export type Pronunciations = Schemas["Pronunciations"];

/* The script */
export type Emotion = Schemas["Emotion"];
export type Loudness = Schemas["Loudness"];
export type Vocalisation = Schemas["Vocalisation"];
export type Delivery = Schemas["Delivery"];
export type Segment = Schemas["Segment"];
export type Scene = Schemas["Scene"];
export type Room = Schemas["Room"];
export type Ambience = Schemas["Ambience"];
export type SoundCue = Schemas["SoundCue"];
/** What is missing stays as it is. A `level` of `null` means "as in the whole book". */
export interface SoundChange {
  sound?: string;
  level?: number | null;
}
export interface NewCue {
  /** Where the words that mention it begin and end. */
  at: number;
  until: number;
  sound: string;
  level?: number | null;
}
export interface SceneChange {
  setting?: string;
  mood?: string;
  room?: Room;
  /** Replaces the list; an empty one means silence. */
  ambience?: { sound: string; level: number | null }[];
}
export type ChapterScript = Schemas["ChapterScript"];
export type SegmentPatch = Partial<Schemas["SegmentPatch"]>;

/* The production */
export type AudioFormat = Schemas["AudioFormat"];
export type OutputSettings = Schemas["OutputSettings"];
export type ProductionSettings = Schemas["ProductionSettings"];
export type EngineInfo = Schemas["EngineInfo"];
export type EngineTier = Schemas["EngineTier"];
export type EngineEntry = Schemas["EngineEntry"];
export type ProviderEntry = Schemas["ProviderEntry"];

/* Projects */
export type StageState = Schemas["StageState"];
export type Stages = Schemas["Stages"];
export type ProjectSummary = Schemas["ProjectSummary"];
export type ProjectDetail = Schemas["ProjectDetail"];
export type ChapterInfo = Schemas["ChapterInfo"];
export type OutputFile = Schemas["OutputFile"];

/* Results */
export type Verdict = Schemas["Verdict"];
export type ClipReport = Schemas["ClipReport"];
export type WordIssue = Schemas["WordIssue"];
export type ChapterReport = Schemas["ChapterReport"];
export type TimelineEntry = Schemas["TimelineEntry"];

/* Jobs */
export type JobKind = Schemas["JobKind"];
export type JobState = Schemas["JobState"];
/** A question to a language model that the user carries to a chat window by hand. */
export type Question = Schemas["Question"];
export type Job = Schemas["Job"];

/** What each kind of job for a book can be told. */
export interface JobRequests {
  analyse: Partial<Schemas["AnalyseRequest"]>;
  render: Partial<Schemas["RenderRequest"]>;
  export: Partial<Schemas["OutputSettings"]>;
}

/* The app */
export type Health = Schemas["Health"];
export type ConfigView = Schemas["ConfigView"];
export type ConfigUpdate = Partial<Schemas["ConfigUpdate"]>;
