# Architecture

Recitara turns a book into an audiobook in six steps. Each step reads files from the
project folder and writes files back, so every step can be repeated, inspected or edited
by hand without redoing the others.

```
 files ──► ingest ──► book.json ──► analysis ──► cast.json + script/ch-NNN.json
                                                      │
                                      casting (design ──► engine voice)
                                                      │
                     render: utterances ─► speech ─► check ─► retry ─► mix ─► master
                                                      │
                                                   export ──► mp3 / m4b / flac / …
```

## Three promises, and what enforces them

1. **Verbatim.** `Chapter.text` is the only text there is. Segments are offsets into it;
   a language model may label a segment but cannot add, drop or alter a word.
   `domain.script.verify_coverage` runs after every script change and before every render.
   Text the reader will not hear (licence, illustration captions, page numbers) is listed
   in `Book.omissions` and shown to the user.
2. **Traceable.** Every trait, voice attribute, line direction and sound carries a `Basis`:
   *documented* (with a quotation we located in the text), *inferred* (with a reason),
   *default*, or *user*. If a quotation the model gives cannot be found in the text, the
   claim is downgraded to *inferred*.
3. **Checked.** Every clip is tested for audibility and transcribed back to words, which
   are compared with the page. Failures are re-recorded; what still fails is reported.

## Packages

Dependencies point downwards only; `import-linter` fails the build otherwise.

| Package | Job | Public entry points |
|---|---|---|
| `domain` | Immutable value types | everything |
| `ports` | Protocols: `LanguageModel`, `SpeechEngine`, `Recogniser`, `SoundLibrary`, `Progress` | everything |
| `speechtext` | Written to spoken form: numbers, abbreviations, pronunciations | `to_spoken(text, *, language, lexicon) -> SpokenText` |
| `audio` | Signal processing on `AudioClip` | `shaping`, `effects`, `loudness`, `resample`, `treatment` |
| `ingest` | Readers for txt, folders, epub, html, md, docx, pdf; chapter detection; Gutenberg client | `load_book(paths, *, options) -> Book`, `gutenberg.search`, `gutenberg.download` |
| `llm` | Anthropic, OpenAI-compatible (OpenAI, Ollama, LM Studio, vLLM, …), relay | `create_language_model(config) -> LanguageModel`, `list_providers()` |
| `analysis` | Quote segmentation, characters, attribution, direction, scenes, cues | `analyse_book(book, model, *, progress, cache_dir) -> Analysis` |
| `casting` | Voice design, engine voices, phases, hand-over between books | `design_voice`, `assign_voices`, `voice_for`, `export_cast`, `import_cast`, `merge_cast` |
| `tts` | One module per speech engine, registry, isolated workers | `registry.list_engines()`, `registry.get_engine(id)` |
| `soundscape` | Sound catalogue, download, synthesis | `create_library(config) -> SoundLibrary` |
| `validation` | Audibility and transcript checks | `check_clip(...) -> ClipReport`, `create_recogniser(name)` |
| `render` | Utterance planning, pauses, timeline, mixing, mastering | `render_chapter(...) -> RenderedChapter` |
| `export` | Encoding, tags, chapter marks, cover | `export_book(...) -> list[Path]` |
| `project` | Project folder, caches, jobs, use cases | `ProjectStore`, `Studio` |
| `server`, `cli` | Thin shells over `project` | HTTP API below, `recitara …` |

## Project folder

```
my-book/
  project.json              title, stage states, ProductionSettings
  source/                   the files as given, never modified
  cover.jpg                 or cover.png
  book.json                 domain.book.Book
  cast.json                 domain.cast.Cast
  script/ch-001.json        domain.script.ChapterScript (file numbers are 1-based)
  reports/ch-001.json       domain.report.ChapterReport
  audio/ch-001.flac         mastered chapter, lossless
  audio/ch-001.json         how it came about: fingerprint, engine, timeline, sound credits
  voices/                   recordings that voices of an imported cast rest on
  output/                   what the user takes away
  cache/                    safe to delete: llm answers, speech clips, sounds
```

Files are written atomically (temporary file, then rename). Speech clips are cached under
a hash of everything that shapes them, so changing one line re-records one line.

## HTTP API

JSON over `/api`. Types are the domain models. The web app generates its TypeScript types
from `/openapi.json`. Errors are `{"detail": "a sentence for the user"}`.

| Method and path | Purpose |
|---|---|
| `GET /api/health` | version, ffmpeg found |
| `GET /api/engines` | `[{info, status}]` for every speech engine |
| `GET /api/engines/{engine}/voices?language=en` | `VoiceCard[]` |
| `POST /api/engines/{engine}/install` | installs an isolated engine; returns a job |
| `GET /api/llm/providers` | providers with `{id, name, models, configured, needs_key, base_url}` |
| `GET /api/llm/providers/{provider}/models` | what the service offers right now |
| `GET /api/config`, `PUT /api/config` | user defaults; keys are write-only (returned as `"set"`/`""`) |
| `GET /api/gutenberg/search?q=` | catalogue entries |
| `GET /api/projects` | summaries: `{id, title, author, words, chapters, stages, updated_at, has_cover}` |
| `POST /api/projects` | multipart: `files[]` (+ `relative_paths[]` for folders) and `options` |
| `POST /api/projects/from-gutenberg` | `{ebook_id}` |
| `GET /api/projects/{id}` | manifest, metadata, stages, settings |
| `PATCH /api/projects/{id}` | `{metadata?, settings?}` |
| `DELETE /api/projects/{id}` | moves it to the trash folder |
| `PUT /api/projects/{id}/cover` | multipart image |
| `GET /api/projects/{id}/cover` | image |
| `GET /api/projects/{id}/chapters` | `[{index, title, words, has_script, has_audio, duration_s, excluded}]` |
| `GET /api/projects/{id}/chapters/{n}` | `Chapter` |
| `PATCH /api/projects/{id}/chapters/{n}` | `{title?, excluded?}` |
| `GET /api/projects/{id}/omissions` | `Omission[]` |
| `GET /api/projects/{id}/pronunciations`, `PUT …/pronunciations` | how names are said |
| `POST /api/projects/{id}/analyse` | `{provider?, model?, chapters?}`; returns a job |
| `GET /api/projects/{id}/cast`, `PUT …/cast` | `Cast` |
| `PUT /api/projects/{id}/cast/{character}` | the same, edited; a changed description gets a new voice |
| `POST /api/projects/{id}/cast/merge` | `{keep, absorb}`: two entries are the same person |
| `GET /api/projects/{id}/cast/{character}` | one `Character` |
| `POST /api/projects/{id}/cast/{character}/recast` | new voice from the design; returns `Character` |
| `POST /api/projects/{id}/cast/{character}/audition` | `{text?, phase?, delivery?}`; returns `audio/wav` |
| `GET /api/projects/{id}/cast/export` | downloads `*.cast.zip` |
| `POST /api/projects/{id}/cast/import` | multipart; returns the merge report |
| `POST /api/projects/{id}/cast/import-from` | `{project_id}`: the same from another book in the library |
| `GET /api/projects/{id}/script/{n}`, `PUT …/script/{n}` | `ChapterScript` |
| `PATCH /api/projects/{id}/script/{n}/segments/{segment}` | `{speaker?, delivery?}` |
| `POST /api/projects/{id}/script/{n}/segments/{segment}/retake` | record this line afresh at the next render |
| `POST /api/projects/{id}/script/{n}/segments/{segment}/preview` | returns `audio/wav` |
| `POST /api/projects/{id}/script/{n}/cues` | `{at, until, sound, level?}`: a sound at a place in the text |
| `PATCH /api/projects/{id}/script/{n}/cues/{cue}`, `DELETE …/script/{n}/cues/{cue}` | `{sound?, level?}` |
| `PATCH /api/projects/{id}/script/{n}/scenes/{scene}` | `{setting?, mood?, room?, ambience?}` |
| `POST /api/projects/{id}/render` | `{chapters?, force?}`; returns a job |
| `GET /api/projects/{id}/reports/{n}` | `ChapterReport` |
| `POST /api/projects/{id}/reports/{n}/accept` | `{utterance_id, accepted}`: somebody listened, and it is fine |
| `GET /api/projects/{id}/timeline/{n}` | when each line is heard |
| `GET /api/projects/{id}/audio/{n}` | mastered chapter; supports range requests |
| `POST /api/projects/{id}/export` | `OutputSettings?`; returns a job |
| `GET /api/projects/{id}/output` | `[{name, size, format, chapter?}]` |
| `GET /api/projects/{id}/output/{name}` | download |
| `GET /api/projects/{id}/output.zip` | all of them at once |
| `GET /api/sounds/preview?description=&loop=` | audio plus licence headers |
| `GET /api/jobs?subject=` | recent jobs, newest first, of a project or an engine |
| `POST /api/jobs/{id}/answer` | `{text}`: the answer to a question carried by hand |
| `GET /api/jobs/{id}`, `DELETE /api/jobs/{id}` | state, cancel |
| `GET /api/jobs/{id}/events` | server-sent events: a `Job` whenever it changes |

One job runs at a time per server, because speech models want the whole machine; others
queue. The server binds to `127.0.0.1` and refuses foreign `Host` and `Origin` headers.

## Decisions

Decision records live in `docs/decisions/`. Add one when you choose between real
alternatives, so the next person knows why.
