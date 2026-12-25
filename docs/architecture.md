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
| `contract` | What the service and its clients say to each other: jobs, summaries, requests, errors; settings by name with their descriptions; and what both interfaces share: `wording`, `editing` | everything |
| `speechtext` | Written to spoken form: numbers, abbreviations, pronunciations | `to_spoken(text, *, language, lexicon) -> SpokenText` |
| `pronunciation` | How words sound: dictionary, guesses, notations of the engines; see [pronunciation.md](pronunciation.md) | `suggest(word)`, `Glossary.in_line(...) -> tuple[SaidAs, ...]` |
| `audio` | Signal processing on `AudioClip` | `shaping`, `effects`, `loudness`, `resample`, `treatment` |
| `ingest` | Readers for txt, folders, epub, html, md, docx, pdf; chapter detection; Gutenberg client | `load_book(paths, *, options) -> Book`, `gutenberg.search`, `gutenberg.download` |
| `llm` | Anthropic, OpenAI-compatible (OpenAI, Ollama, LM Studio, vLLM, …), relay | `create_language_model(config) -> LanguageModel`, `list_providers()` |
| `analysis` | Quote segmentation, characters, attribution, direction, scenes, cues | `analyse_book(book, model, *, progress, cache_dir) -> Analysis`, `words.list_words(book, model) -> WordList` |
| `casting` | Voice design, engine voices, phases, hand-over between books | `design_voice`, `assign_voices`, `voice_for`, `export_cast`, `import_cast`, `merge_cast` |
| `tts` | One module per speech engine, registry, isolated workers | `registry.list_engines()`, `registry.get_engine(id)` |
| `soundscape` | Sound catalogue, download, synthesis | `create_library(config) -> SoundLibrary` |
| `validation` | Audibility and transcript checks | `check_clip(...) -> ClipReport`, `create_recogniser(name)` |
| `render` | Utterance planning, pauses, timeline, mixing, mastering | `render_chapter(...) -> RenderedChapter` |
| `export` | Encoding, tags, chapter marks, cover | `export_book(...) -> list[Path]` |
| `project` | Project folder, caches, jobs, use cases | `ProjectStore`, `Studio` |
| `service` | The background process: HTTP API below, the queue's owner, its life | `python -m recitara.service` |
| `client` | One typed method per route; finds the service or starts it | `connect() -> Client`, `Client.events()` |
| `desktop` | The window: Qt, a client of the service; see [window.md](window.md) | `recitara-window` |
| `cli` | The command line | `recitara …` |
| `internet` | Every host there is and what for, whether we may go online, and the refusal if not | `allow(address, what)`, `HOSTS`, `is_offline()` |
| `paths`, `files`, `surroundings`, `fetch`, `extras`, `licences` | Single modules for everybody: where data is kept, how files are written, moved and locked, whose environment counts, downloads, how to install what is missing, what all of this is made of | |

## Project folder

```
my-book/
  project.json              title, stage states, ProductionSettings
  source/                   the files as given, never modified
  cover.jpg                 or cover.png
  book.json                 domain.book.Book
  cast.json                 domain.cast.Cast
  script/ch-001.json        domain.script.ChapterScript (file numbers are 1-based)
  words.json                domain.pronunciation.WordList: names and unusual words, how they are said
  reports/ch-001.json       domain.report.ChapterReport
  audio/ch-001.flac         mastered chapter, lossless
  audio/ch-001.json         how it came about: fingerprint, engine, timeline, sound credits
  voices/                   recordings that voices of an imported cast rest on
  output/                   what the user takes away
  cache/                    safe to delete: llm answers, speech clips, sounds
```

Files are written atomically (temporary file, then rename). Speech clips are cached under
a hash of everything that shapes them, so changing one line re-records one line.

Beside the projects is the folder `trash`. A removed project is moved there as it is, under its id
and the time in UTC: `emma-20260131-184500`. That name is all the trash knows, so it needs no list
that could be wrong. Folders that begin with `.deleting-` are on their way out and nobody's book.

## The background service

A book takes hours to record. So one process, the *service*, does the work, and the window
and the command line are its clients. They can come and go.

- **One per data folder.** It holds the lock `.jobs.lock` while it lives, and it alone owns
  `jobs.json`. One long job runs at a time, because speech models want the whole machine. Writing
  the finished files takes a moment and goes on beside it, and so do questions that a person
  answers by hand. Two jobs about the same book never run at once: the later one waits.
- **Found through a file.** `service.json` in the data folder holds process, port, version, a
  digest of everything that can be asked and answered, and a secret token. Only its owner can read
  it. The port is any free one on `127.0.0.1`.
- **Started by whoever comes first.** `recitara.client.connect()` reads the file, has whoever
  answers there prove that it is the service, and otherwise starts `python -m recitara.service`
  in a session of its own. A lock keeps two clients from starting two. A service from
  before an update is replaced if it has nothing to do; if it is at work, the client says so. An
  update shows in the version or in the digest: a copy of the source changes between versions, too.
- **Ends by itself** after five minutes without a job, a request or a client that listens to
  `/api/events`. `POST /api/quit` ends it at once, but not over unfinished work unless told to.
- **A crash loses little.** What was running is marked as interrupted by the next service;
  finished chapters and cached speech are on disk. A client notices, and starts another one.
- **Keys come along.** A client sends the keys in its environment with every request. The
  service uses them for that request and the job it starts, and never stores them.
- Whatever computes for long or loads a speech model goes through the service, from the command
  line too. Commands that only read or edit may work on the project's files directly.
  Locks in the project folder, whole-file replacement and checks for changed files make that
  safe, and the service notices the change within a second.

`contract`, `client` and `desktop` import neither numpy nor any feature package, which keeps the
start of the window and of small commands quick. The layer rules check that, too.

## The internet

Every request to another computer goes through `internet.allow` first, which refuses it if Recitara
is set to stay offline: by the setting `offline`, or by the variable `RECITARA_OFFLINE`, which
travels with a request like a key. `internet.HOSTS` is the list of everybody we contact.
`tests/unit/test_internet.py` finds a new way out that does not ask, or a host that is not listed;
`tests/integration/test_offline.py` makes a book while Python refuses every connection.

Libraries are not to go online behind our back either. `recitara/__init__.py` switches off what they
would report to their makers, before they can be loaded. The process of an isolated engine cannot
reach other computers at all, except while the engine is being installed.

## HTTP API

JSON over `/api`, with `Authorization: Bearer <token>`. Types are those of `domain` and
`contract`. Errors are `{"detail": "a sentence for the user", "kind": "busy"}`. Files are
named by their path, because both sides are on the same computer. `docs/api.md` says more.

| Method and path | Purpose |
|---|---|
| `GET /api/health` | version, process, ffmpeg found |
| `GET /api/events` | server-sent events: all jobs and projects, whenever one changes |
| `GET /api/checkup?ask=` | whether everything is in place: `[{part, condition, detail, remedy, not_asked}]`; a language model on the internet is contacted only with `ask` |
| `POST /api/quit` | `{stop_work?}`: end the service; refused while there is work |
| `GET /api/engines` | `[{info, status}]` for every speech engine |
| `GET /api/engines/{engine}/voices?language=en` | `VoiceCard[]` |
| `POST /api/engines/{engine}/install` | installs an isolated engine; returns a job |
| `DELETE /api/engines/{engine}/install` | deletes what that created |
| `GET /api/downloads` | what can be fetched in advance: name, size, hosts, whether it is here |
| `POST /api/downloads/{what}` | fetches `listening`, `sounds`, `catalogue`, `voices` or an engine; returns a job |
| `POST /api/engines/{engine}/try` | `{text}`; returns `audio/wav` |
| `GET /api/llm/providers` | providers with `{id, name, models, configured, needs_key, base_url}` |
| `GET /api/llm/providers/{provider}/models` | what the service offers right now |
| `GET /api/config`, `PATCH /api/config` | user defaults; keys are write-only (returned as `"set"`/`""`) and go to the [credential store](decisions/0007-keys-in-the-credential-store.md) |
| `GET /api/gutenberg/search?q=` | catalogue entries |
| `GET /api/projects` | summaries: `{id, title, author, words, chapters, stages, updated_at, has_cover}` |
| `POST /api/projects` | `{paths, options?, reuse?}`: files or folders to copy; returns `{project, known}` |
| `POST /api/projects/from-gutenberg` | `{ebook_id, options?, reuse?}`; the same |
| `GET /api/projects/{id}` | manifest, metadata, stages, settings |
| `PATCH /api/projects/{id}` | `{metadata?, settings?}` |
| `DELETE /api/projects/{id}` | moves it to the trash; `Location` says where it is there |
| `GET /api/trash` | `{folder, size, books: [{entry, project, title, author, discarded_at, size, path}]}` |
| `DELETE /api/trash` | deletes everything in the trash for good |
| `GET /api/trash/{entry}` | one book in the trash |
| `DELETE /api/trash/{entry}` | deletes this one for good |
| `POST /api/trash/{entry}/restore` | puts it back; returns its summary, with another id if the old one is taken |
| `PUT /api/projects/{id}/cover` | `{path}` of an image |
| `GET /api/projects/{id}/cover` | `{path, changed_at}` |
| `GET /api/projects/{id}/chapters` | `[{index, title, words, has_script, has_audio, duration_s, excluded}]` |
| `GET /api/projects/{id}/chapters/{n}` | `Chapter` |
| `PATCH /api/projects/{id}/chapters/{n}` | `{title?, excluded?}` |
| `GET /api/projects/{id}/omissions` | `Omission[]` |
| `GET /api/projects/{id}/pronunciations`, `PUT …/pronunciations` | what the user decided about words, as one table |
| `GET /api/projects/{id}/words` | names and unusual words, how they are said and how we know; doubtful and frequent ones first |
| `PATCH /api/projects/{id}/words` | `{word, said}`: say it like this; empty: forget it. Returns the list |
| `POST /api/projects/{id}/words/hear` | `{word, said?, in_sentence?}`: the narrator says it; returns `audio/wav` |
| `POST /api/projects/{id}/make` | `{provider?, model?, chapters?, folder?, force?}`: read, record and export what is missing; with `force`, record all of it again; returns a job |
| `POST /api/projects/{id}/analyse` | `{provider?, model?, chapters?}`; returns a job |
| `GET /api/projects/{id}/cast`, `PUT …/cast` | `Cast` |
| `POST /api/projects/{id}/cast` | `{name, voice, age?, line?}`: somebody the reading missed; returns `Character` with a voice |
| `PUT /api/projects/{id}/cast/{character}` | the same, edited; a changed description gets a new voice |
| `POST /api/projects/{id}/cast/merge` | `{keep, absorb}`: two entries are the same person |
| `GET /api/projects/{id}/cast/{character}` | one `Character` |
| `POST /api/projects/{id}/cast/{character}/recast` | new voice from the design; returns `Character` |
| `POST /api/projects/{id}/cast/{character}/audition` | `{text?, phase?, delivery?}`; returns `audio/wav` |
| `POST /api/projects/{id}/cast/export` | `{path}` to write a `*.cast.zip` to |
| `POST /api/projects/{id}/cast/import` | `{path}`; returns the merge report |
| `POST /api/projects/{id}/cast/import-from` | `{project_id}`: the same from another book in the library |
| `GET /api/projects/{id}/script/{n}`, `PUT …/script/{n}` | `ChapterScript` |
| `PATCH /api/projects/{id}/script/{n}/segments/{segment}` | `{speaker?, delivery?}` |
| `POST /api/projects/{id}/script/{n}/segments/{segment}/retake` | record this line afresh at the next render |
| `POST /api/projects/{id}/script/{n}/segments/{segment}/preview` | returns `audio/wav` |
| `POST /api/projects/{id}/script/{n}/cues` | `{at, until, sound, level?}`: a sound at a place in the text |
| `PATCH /api/projects/{id}/script/{n}/cues/{cue}`, `DELETE …/script/{n}/cues/{cue}` | `{sound?, level?}` |
| `PATCH /api/projects/{id}/script/{n}/scenes/{scene}` | `{setting?, mood?, room?, ambience?}` |
| `GET /api/projects/{id}/downloads?work=make` | what `make`, `render` or `analyse` would fetch from the internet, and what it would go without |
| `POST /api/projects/{id}/render` | `{chapters?, force?}`; returns a job |
| `GET /api/projects/{id}/reports/{n}` | `ChapterReport` |
| `POST /api/projects/{id}/reports/{n}/accept` | `{utterance_id, accepted}`: somebody listened, and it is fine |
| `GET /api/projects/{id}/timeline/{n}` | when each line is heard |
| `GET /api/projects/{id}/audio/{n}` | `{path, changed_at}` of the mastered chapter |
| `POST /api/projects/{id}/export` | `{output?, chapters?, folder?}`; returns a job |
| `GET /api/projects/{id}/output` | `[{name, path, size, format, chapter?}]` |
| `GET /api/sounds/preview?description=&loop=` | audio plus licence headers |
| `GET /api/jobs?subject=` | recent jobs, newest first, of a project or an engine |
| `POST /api/jobs/{id}/answer` | `{text}`: the answer to a question carried by hand |
| `GET /api/jobs/{id}`, `DELETE /api/jobs/{id}` | state, cancel |
| `GET /api/jobs/{id}/events` | server-sent events: a `Job` whenever it changes |

## Decisions

Decision records live in `docs/decisions/`. Add one when you choose between real
alternatives, so the next person knows why.
