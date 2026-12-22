# The HTTP API

`docs/architecture.md` lists the routes. This page says what a list cannot. The exact shapes
are in the OpenAPI document, served at `/openapi.json` and written without a server by

```bash
uv run python -m recitara.server.openapi openapi.json
```

It is made for generating types: operation ids are the function names, and every field the
server always sends is marked as required, even if a request may leave it out.

## Conventions

- Chapters are addressed by their `index`, counted from 0, as in the domain model. Only file
  names and the command line count from 1.
- `PATCH` changes the fields it is given, at any depth. `PUT` replaces.
- Every failure is `{"detail": "a sentence for the user"}`:

| Status | Meaning |
|---|---|
| 400 | refused or failed, for the reason given |
| 401, 403 | token missing; request from another website |
| 404 | no such project, chapter, character, file or job |
| 409 | not now: another job is busy with the book, an earlier step is missing, or the project cannot be read |
| 412 | changed somewhere else in the meantime |
| 413 | upload too large |
| 422 | the change is not valid, or would leave text unspoken |
| 500 | a bug, with a reference into the log |

- What the user changes is marked as decided by the user (`basis: "user"`), whether the client
  does it or not, and survives a new analysis. Choosing a voice locks it. Changing the
  description of an unlocked voice casts a new one. Once a scene or a sound was changed, a new
  analysis leaves all scenes and sounds of that chapter alone.
- `POST …/export` takes `chapters` as a query parameter. Without it the book must be complete.

## Two people, two tabs

Answers with a cast, a character or a script carry an `ETag`. Send it back as `If-Match` with
a change, and the change is refused with a `412` if somebody else was faster. Changes to
lines, sounds and scenes count as changes to the chapter's script and answer with its new
`ETag`; a character may also be changed on the strength of the whole cast's `ETag`. Without
the header the last one wins.

## Is it up to date?

`stages` in a project says for each step whether it is `done`, whether it is `stale`, which
chapters are `pending`, and a sentence to show. None of this is stored as a flag that somebody
could forget to set. A chapter's recording keeps a fingerprint of everything that can be heard
in it: text, script, the voices of those who speak in it, settings, engine, pronunciations. If
the fingerprint of what is on disk now differs, the chapter needs recording again. Changes
nobody can hear, such as a summary or a confirmed speaker, do not count.

## Jobs

Analysing, recording, exporting and installing run one after the other (a waiting job says for
what) and answer `202` with a
`Job`. `GET /api/jobs/{id}/events` streams `Job` objects, starting with the current state:

```js
const events = new EventSource(`/api/jobs/${id}/events`);
events.onmessage = ({ data }) => show(JSON.parse(data));
```

- States are `queued`, `running`, `succeeded`, `failed`, `cancelled`. The stream ends after
  one of the last three. A client that reconnects then gets a `204` and stops by itself.
- The server looks for news five times a second and sends the latest state only.
- `result.warnings` holds what the user should know although nothing failed.
- Cancelling takes effect at the next step. Finished chapters and cached speech are kept.
- With the provider `relay` a person carries the questions to a chat window. While the job
  waits, it has a `question`; `POST /api/jobs/{id}/answer` hands in the answer. If that cannot
  be used, the next question says why. Such jobs have a queue of their own, because an answer
  may take days and nothing else should wait for it.
- After a quiet minute the speech models are removed from memory.
- A job that was cut off because the server stopped is `failed` with `interrupted: true`.
  Sending the same request again goes on where it stopped.

## Uploads

`POST /api/projects` takes `files`, for folders also `relative_paths` in the same order, and
`options` as a JSON text (`IngestOptions`). One request may carry 500 MB. In a folder, files
that are not books are left out and listed in `passed_over`; anywhere else they are an error, so
that no chapter goes missing unnoticed.

## Sound

`…/audition`, `…/preview` and `/api/sounds/preview` answer with WAV. Text in headers is
percent-encoded UTF-8: `X-Recitara-Text` is what an audition says, and `X-Sound-Title`,
`X-Sound-Author`, `X-Sound-Licence`, `X-Sound-Source` tell where a sound comes from.

## Security

The server is meant for one person on one computer, but every website that person visits can
send requests to it. Therefore:

- It listens on `127.0.0.1` and accepts only local names in the `Host` header, which defeats
  DNS rebinding.
- A request whose `Origin` is not the server itself is refused, and so is an API request the
  browser marks as `Sec-Fetch-Site: cross-site`. A development proxy must pass the `Host`
  header on unchanged, which is Vite's default.
- Beyond localhost a token is required, as a cookie set by opening the printed address, or as
  `Authorization: Bearer …`.
- Project ids and file names are checked against what exists; they are never joined to a path
  unseen.
- The content security policy allows scripts from the server only. The web app must not use
  inline scripts.
- Keys can be written but not read: the answer is `"set"` or `""`. Sending `"set"` back leaves
  a key alone, an empty text deletes it.
