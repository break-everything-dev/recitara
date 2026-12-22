# The web app

A React app in `web/`, built into `src/recitara/server/static/` and served by
`recitara serve`. It works offline: fonts and icons are part of the build.

```bash
cd web
npm ci
npm run dev:mock     # works on its own, with a mock server and a sample book
npm run dev          # talks to a real server, http://127.0.0.1:8765 unless RECITARA_BACKEND is set
npm run check        # types, lint, format, tests
npm run build        # into the Python package
npm run types        # after the API changed, see below
```

## Where things are

| Folder                  | Holds                                                          | May import                               |
| ----------------------- | -------------------------------------------------------------- | ---------------------------------------- |
| `src/model`             | everything that decides or words something, as plain functions | API types only                           |
| `src/api`               | client, queries, jobs, connection watch, generated types       | `model`                                  |
| `src/audio`             | the one loudspeaker of the app                                 | `api`, `model`                           |
| `src/components`        | parts used by several screens, and the notices                 | the above                                |
| `src/features/<screen>` | one folder per screen                                          | the above, and pickers shared by screens |
| `src/shell`             | what surrounds the screens: spine, banner, open book           | everything                               |
| `src/design`            | tokens, base styles, voice colours                             | nothing                                  |
| `mock`                  | a stand-in server for development and tests                    | API types only                           |
| `tools`                 | what the build needs besides Vite                              | nothing                                  |

If you want to change a sentence or a rule, look in `src/model` first: it has no React in it and
is where most tests are.

## Types come from the server

`web/openapi.json` is a copy of the server's document and `src/api/schema.ts` is generated from
it. After changing the API:

```bash
uv run python -m recitara.server.openapi web/openapi.json
cd web && npm run types && npm run check
```

Screens import from `src/api/types.ts`, which gives the generated types their short names. The
mock server uses the same types, so it cannot drift away unnoticed.

## Design

The idea is a stage manager's **prompt book**: the script in the middle, who speaks on the left,
what is heard on the right, and every actor's lines in their own highlighter.

- **The book gives the colour.** `model/cover.ts` picks a book cloth from the title. It binds the
  spine on the left and tints the desk everything lies on (`--cloth`). Books without a cover get
  one made of their title and a large punctuation mark: how print tells a voice what to do.
- **Signal colours mean one thing each**, like cue lights backstage. Green (`--go`) makes a sound
  or sets work going, amber (`--wait`) needs you, red (`--stop`) went wrong. A button that does
  neither is ink or outline, however important it is.
- **Three typefaces.** Besley for titles and names, a Clarendon as on Victorian playbills. Cabin
  for the interface. Literata only for words from the book, so that you always know who is
  talking: the author or the app.
- **Signs of origin.** Solid underline and quotation mark: from the book. Dotted: inferred.
  Double, with a pencil: your choice. Always with words for screen readers and in the panel.
- **Voice colours** (`model/voiceColour.ts`) are twelve hues, then the same hues with another
  underline. The name stands next to every line, so colour is only ever a help.
- Paper has square corners, things you press have round ones. No shadows, no gradients as
  decoration. Motion only shows what changed, and stops with `prefers-reduced-motion`.

Text is shown with curly quotes and real dashes (`model/typeset.ts`). Only the look changes: what
is spoken, and every offset, still comes from the file.

### Words

The button says what it does, and the message afterwards uses the same verb. Say _reading_ (the
language model's pass), _cast_, _script_, _line_, _recording_, _voices_; never TTS, inference,
render, segment, utterance. British spelling. Errors say what happened and what to do next.

## Behaviour worth knowing

- **Changes show at once** (`api/optimistic.ts`) and are taken back, with a notice, if the server
  refuses. Changes to the same thing are sent one after the other.
- **Changes say what they are based on** (`api/versions.ts`): the `ETag` of the script, the
  character or, for a character not touched yet, the whole cast. If another tab was faster, the
  server refuses, the page shows the latest state and says why.
- **Changing a script** goes through one mutation (`features/script/useScriptChange.ts`). What can
  be changed is listed in `model/scriptChanges.ts`, each as a request, how the script will probably
  look, and what the answer means. A new kind of change belongs there.
- **Selected words** find their place in the chapter by the `data-start` of each piece of text and
  `plainOffset`, because dashes are shown shorter than they are.
- **A voice follows its description.** The server casts a new one when a description changes, unless
  it is locked. The panel only says so and offers to hear it.
- **Reading by hand** needs no special mode: whenever the running job has a `question`, the Text
  page puts it across the whole width (`features/text/QuestionDesk.tsx`).
- **Jobs** are followed by server-sent events. The list of jobs is read when a book is opened, so
  progress survives a reload. The time left appears after 20 seconds and 2 % of the work.
- **The server went away**: the first request that gets no answer raises a banner and starts
  knocking at `/api/health`. When it answers, everything on screen is read again.
- **Follow-along** lights up sentences. The timeline knows where a line starts and ends; inside a
  long line an even pace is assumed, which is right to within a few words.
- **Notes in the margin** are placed next to their line by measuring (`components/useMargin.ts`).
- **The chapter pattern** is tried in the browser before anything is uploaded, on the first line
  of every block after an empty line, as `recitara.ingest` does. Python's `(?i)` and `(?P<…>)`
  are translated; other differences between the two dialects are not.

## Licences

The build writes `licences.txt` with the licence text of every font and library that ended up in
the app (`tools/licences.ts`) and fails if a package comes without one. Settings links to it.

## Tests

`tests/model` covers rules and wording. `tests/pages` runs the whole app against the mock server
in jsdom, through the same requests as in a browser. There are no snapshots.

The mock server has a few states for screenshots: `POST /api/__mock/shelf`, `empty`, `recording`,
`finished`. `MOCK_STEP_MS` sets how fast its jobs run.
