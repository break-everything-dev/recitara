/** Engines, language models and catalogue entries the mock server offers. */

import type {
  CatalogueEntry,
  ConfigView,
  EngineEntry,
  EngineInfo,
  ProductionSettings,
  ProviderEntry,
} from "../../src/api/types";

const capabilities = {
  voice_design: false,
  voice_cloning: false,
  voice_blending: false,
  emotion: false,
  loudness: false,
  pace: true,
  vocalisations: false,
  deterministic: true,
  languages: ["en"],
  max_chars: 400,
  parallel_requests: 1,
};

const info = (
  changes: Partial<EngineInfo> & Pick<EngineInfo, "id" | "name" | "tier">,
): EngineInfo => ({
  summary: "",
  licence: "",
  homepage: "",
  needs_gpu: false,
  download_mb: 0,
  realtime_factor: null,
  tested: false,
  recommended_for: "",
  capabilities,
  ...changes,
});

const ready = { available: true, reason: "", fix: "" };

export const engines: EngineEntry[] = [
  {
    info: info({
      id: "kokoro",
      name: "Kokoro",
      tier: "local",
      realtime_factor: 0.07,
      capabilities: { ...capabilities, voice_blending: true },
      summary: "Small, natural voices that can be blended. The best balance for most computers.",
      licence: "Apache 2.0. You may share and sell what you make.",
      download_mb: 340,
      tested: true,
      recommended_for: "Most books on an ordinary computer",
    }),
    status: ready,
  },
  {
    info: info({
      id: "piper",
      name: "Piper",
      tier: "local",
      realtime_factor: 0.07,
      summary: "Very quick, with hundreds of slightly plainer voices.",
      licence: "GPL program, voices vary. You may share what you make.",
      download_mb: 130,
      tested: true,
      recommended_for: "Large casts and slow computers",
    }),
    status: ready,
  },
  {
    info: info({
      id: "chatterbox",
      name: "Chatterbox",
      tier: "local",
      realtime_factor: 10,
      summary: "Expressive acting. Works best with a graphics card.",
      licence: "MIT. You may share and sell what you make.",
      download_mb: 3200,
      needs_gpu: true,
    }),
    status: {
      available: false,
      reason: "Chatterbox is not installed yet.",
      fix: "recitara engines install chatterbox",
    },
  },
  {
    info: info({
      id: "elevenlabs",
      name: "ElevenLabs",
      tier: "remote",
      realtime_factor: 0.6,
      summary: "Very expressive voices, made to order from a description.",
      licence: "Paid service. What you may do with the audio depends on your plan.",
      recommended_for: "The most human result, if you have a plan",
    }),
    status: {
      available: false,
      reason: "Needs a key.",
      fix: "Add your ElevenLabs key in Settings.",
    },
  },
  {
    info: info({
      id: "openai",
      name: "OpenAI speech",
      tier: "remote",
      realtime_factor: 0.6,
      summary: "A handful of steerable voices.",
      licence: "Paid service. You must tell listeners that the voice is synthetic.",
    }),
    status: { available: false, reason: "Needs a key.", fix: "Add your OpenAI key in Settings." },
  },
  {
    info: info({
      id: "openai-compatible",
      name: "Your own speech server",
      tier: "remote",
      summary: "Any server that speaks the language of OpenAI, on this computer or elsewhere.",
      licence: "Depends on the server.",
    }),
    status: {
      available: false,
      reason: "No server address has been set.",
      fix: "Enter the address in the settings.",
    },
  },
  {
    info: info({
      id: "espeak",
      name: "eSpeak NG",
      tier: "classic",
      realtime_factor: 0.07,
      summary: "Clear, robotic, and quick on anything.",
      licence: "GPL program. You may share what you make.",
      tested: true,
      recommended_for: "Checking a script in seconds",
    }),
    status: ready,
  },
  {
    info: info({
      id: "flite",
      name: "Flite",
      tier: "classic",
      realtime_factor: 0.07,
      summary: "A few plain American voices.",
      licence: "Free for any use.",
    }),
    status: {
      available: false,
      reason: "Flite was not found.",
      fix: "Install the package “flite”.",
    },
  },
];

export const providers: ProviderEntry[] = [
  {
    id: "anthropic",
    name: "Anthropic",
    models: ["claude-opus-4-8", "claude-haiku-4-5"],
    default_model: "claude-opus-4-8",
    configured: true,
    needs_key: true,
    base_url: "",
    note: "Reads long books in large pieces. Paid by use.",
  },
  {
    id: "openai",
    name: "OpenAI",
    models: ["gpt-5.1", "gpt-5.1-mini"],
    default_model: "gpt-5.1",
    configured: false,
    needs_key: true,
    base_url: "",
    note: "Paid by use.",
  },
  {
    id: "ollama",
    name: "Ollama, on this computer",
    models: ["qwen3:8b", "gemma3:12b"],
    default_model: "qwen3:8b",
    configured: true,
    needs_key: false,
    base_url: "http://127.0.0.1:11434/v1",
    note: "Free and private. Slower, and less sure of who is speaking.",
  },
  {
    id: "openai-compatible",
    name: "Another server",
    models: [],
    default_model: "",
    configured: true,
    needs_key: false,
    base_url: "",
    note: "LM Studio, vLLM or any server that speaks the same language.",
  },
  {
    id: "relay",
    name: "By hand, through any chat window",
    models: [],
    default_model: "",
    configured: true,
    needs_key: false,
    base_url: "",
    note: "Writes each question to a file.",
  },
];

export const config: ConfigView = {
  engine: "auto",
  llm_provider: "anthropic",
  llm_model: "claude-opus-4-8",
  llm_base_url: "",
  speech_base_url: "",
  llm_context_tokens: null,
  allow_sound_download: true,
  sound_folder: "",
  keys: { anthropic: "set", openai: "", elevenlabs: "", azure: "", "azure.region": "" },
};

export const settings: ProductionSettings = {
  cast_mode: "full_cast",
  reading_style: "dramatic",
  engine: "auto",
  language: "en",
  seed: 7,
  variation: 1,
  soundscape: { enabled: true, bed_level: 0.05, cue_level: 0.5, room_acoustics: true },
  pauses: {
    sentence: 0.35,
    paragraph: 0.7,
    speaker_change: 0.4,
    scene_break: 2,
    after_heading: 1.4,
    chapter_end: 2.5,
  },
  validation: { enabled: true, recogniser: "auto", min_match: 0.9, max_retries: 2 },
  output: {
    formats: ["mp3"],
    one_file_per_chapter: true,
    sample_rate: 44100,
    bit_depth: 16,
    bitrate_kbps: 128,
    loudness_lufs: -19,
    peak_dbtp: -3,
  },
};

const entry = (id: number, title: string, author: string): CatalogueEntry => ({
  id,
  title,
  author,
  language: "en",
  url: `https://www.gutenberg.org/ebooks/${id}`,
});

export const catalogue: CatalogueEntry[] = [
  entry(14522, "The Canterville Ghost", "Oscar Wilde"),
  entry(174, "The Picture of Dorian Gray", "Oscar Wilde"),
  entry(844, "The Importance of Being Earnest: A Trivial Comedy for Serious People", "Oscar Wilde"),
  entry(902, "The Happy Prince, and Other Tales", "Oscar Wilde"),
  entry(145, "Middlemarch", "George Eliot"),
  entry(1661, "The Adventures of Sherlock Holmes", "Arthur Conan Doyle"),
  entry(36, "The War of the Worlds", "H. G. Wells"),
  entry(84, "Frankenstein; Or, The Modern Prometheus", "Mary Wollstonecraft Shelley"),
];
