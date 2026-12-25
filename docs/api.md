# The HTTP API

`docs/architecture.md` lists the routes. This page says what a list cannot. In Python nobody
needs it: `recitara.client` has a method for every route, with types.

```python
from recitara.client import connect

client = connect()  # starts the background service if it is not running
book = client.create_project(["emma.epub"], reuse=True).project
for job in client.follow(client.make(book.id).id):
    print(job.message)
```

The exact shapes are in `recitara.contract`, and as an OpenAPI document at `/openapi.json`.

## Conventions

- Chapters are addressed by their `index`, counted from 0, as in the domain model. Only file
  names and the command line count from 1.
- `PATCH` changes the fields it is given, at any depth. `PUT` replaces.
- Paths are absolute. The service runs in a folder of its own.
- Every failure is `{"detail": "a sentence for the user", "kind": …}`. The kind says which
  class of `recitara.contract.errors` it was, and the client raises that class again:

| Status | Meaning |
|---|---|
| 400 | refused or failed, for the reason given |
| 401, 403 | token missing; request from a web page |
| 404 | no such project, chapter, character, file or job |
| 409 | not now: another job is busy with the book, an earlier step is missing, or the project cannot be read |
| 412 | changed somewhere else in the meantime |
| 422 | the change is not valid, or would leave text unspoken |
| 500 | a bug, with a reference into the log |

- What the user changes is marked as decided by the user (`basis: "user"`), whether the client
  does it or not, and survives a new analysis. Choosing a voice locks it. Changing the
  description of an unlocked voice casts a new one. Once a scene or a sound was changed, a new
  analysis leaves all scenes and sounds of that chapter alone.
- `POST …/export` without `chapters` needs a complete book.

## Settings

`settings` of a project holds every choice about it, and `PATCH /api/projects/{id}` changes some of
them. What each one does, its limits and its unit are part of the OpenAPI document, and in Python
`recitara.contract.settings.list_settings` returns them ready to be shown. There is nowhere else to
describe a setting: write the words for listeners in `domain/settings.py`, those for the defaults in
`contract/services.py`, and the window, the command line and the manual have them.

- The language of the book (`metadata.language`) and that of the reading (`settings.language`) are
  one thing. Changing either changes both, and `auto` chooses the speech engine again.
- `obstacle` says why no line can be recorded as things are: the engine that was chosen does not
  read the language. An engine that is only not installed yet is no obstacle.
- What a change has put out of date is seen by comparing `stages` before and after;
  `recitara.contract.consequences` puts it in words.

## The trash

`DELETE /api/projects/{id}` moves a project to the trash and answers `204`; the header `Location`
leads to it there. `GET /api/trash` lists what is in it, with the bytes each book still takes. Books
are named by `entry`, not by the id of the project, because the same book can be there twice.
Restoring answers with the summary of the project, whose id differs from the old one if that is taken
by now. Only the two `DELETE` routes under `/api/trash` delete anything, and nothing does so by
itself. If a program holds a file open, moving is refused with a `409` and nothing has changed.

## Two people, two windows

Answers with a cast, a character or a script carry an `ETag`. Send it back as `If-Match` with
a change, and the change is refused with a `412` if somebody else was faster. Changes to
lines, sounds and scenes count as changes to the chapter's script and answer with its new
`ETag`; a character may also be changed on the strength of the whole cast's `ETag`. Without
the header the last one wins. In the client that is `Versioned.version` and `based_on=`. A version
is worked out from the content (`contract/versions.py`), so a client that has the whole cast can
also name the version of one character in it: the one its user has before them.

## Is it up to date?

`stages` in a project says for each step whether it is `done`, whether it is `stale`, which
chapters are `pending`, and a sentence to show. None of this is stored as a flag that somebody
could forget to set. A chapter's recording keeps a fingerprint of everything that can be heard
in it: text, script, the voices of those who speak in it, settings, engine, pronunciations. If
the fingerprint of what is on disk now differs, the chapter needs recording again. Changes
nobody can hear, such as a summary or a confirmed speaker, do not count.

## Jobs

Analysing, recording, exporting, making and installing answer `202` with a `Job`. Long ones run one
after the other; a waiting job says for what. An `export`, and a `make` with nothing left but the
files, go on beside them. Jobs about the same book always run in the order they were asked for.

- States are `queued`, `running`, `succeeded`, `failed`, `cancelled`.
- `make` has several parts. `step` says which one it is at, and `done`, `total` and the time
  left count within that part.
- Asking again with the same body for something that still waits returns the waiting job. For
  `make` that also holds once it runs: there is never a second one behind the first.
- `result` is the outcome of the use case. `result.warnings` holds what the user should know
  although nothing failed.
- `bug: true` marks a failure that is a mistake in Recitara; the log has details.
- Cancelling takes effect at the next step. Finished chapters and cached speech are kept.
- With the provider `relay` a person carries the questions to a chat window. While the job
  waits, it has a `question`; `POST /api/jobs/{id}/answer` hands in the answer. If that cannot
  be used, the question comes back with the same `number`, one more in `refusals`, the reason in
  `refused` and a message for the chat in `complaint`. After three such answers the reading goes on
  without one, and the `note` of the next question says so. Such jobs have a queue of their own,
  because an answer may take days and nothing else should wait for it. Once a `make` goes on to
  record, it queues for the machine like any other job.
- After a quiet minute the speech models are removed from memory.
- A job that was cut off because the service stopped is `failed` with `interrupted: true`.
  Sending the same request again goes on where it stopped.

## Events

`GET /api/events` is one stream for as long as a client lives. While it is open, the service
does not end by itself.

- `news` holds the `jobs` and `projects` that changed. The first one after connecting has
  `complete: true` and holds everything, so that nothing is missed in between. A project comes
  with the time of its last change, or `null` if it is gone; read what you show of it afresh.
- `farewell` comes last if the service ends on purpose, with a `reason`.
- Jobs are looked at five times a second, projects once. Only the latest state is sent.
- A comment every five seconds shows that the service is alive.

`GET /api/jobs/{id}/events` sends one job as `job` whenever it changes, until it is finished.
`Client.events()` and `Client.follow()` read them; the former connects again if need be.

## Sound

`…/audition`, `…/words/hear`, `…/preview` and `/api/sounds/preview` answer with WAV. Text in
headers is percent-encoded UTF-8: `X-Recitara-Text` is what an audition says, and `X-Sound-Title`,
`X-Sound-Author`, `X-Sound-Licence`, `X-Sound-Source` tell who made a sound and which page states
its licence, `X-Sound-Server` the computer it was fetched from; empty if it was not.

## Keys

Keys can be written but not read: the answer is `"set"` or `""`. Sending `"set"` back leaves a
key alone, an empty text deletes it.

A client sends the keys in its own environment along with every request, packed into the header
`X-Recitara-Keys`: only the variables listed in `recitara.contract.keys`, and only to the
service. They hold for that request and for the job it starts. They are not written to disk, to
the log or into a job, and a service does not inherit them from the client that starts it.

## Security

The service is meant for one person on one computer, but other users and every website that
person visits can send requests to it. Therefore:

- It listens on `127.0.0.1`, on a port that is different each time.
- Every request needs the token, as `Authorization: Bearer …`. It is new with every start, and
  the file that holds it is readable by its owner only. (On Windows that is a matter of the
  folder it is in, which is the user's own.)
- Only local names are accepted in the `Host` header, which defeats DNS rebinding.
- Whatever has an `Origin` or a `Sec-Fetch-Site` header comes from a web page and is refused.
- Project ids are checked against what exists; they are never joined to a path unseen.
- A client does not trust the port either. A service may crash, and another program may be
  listening there a moment later. So every new connection begins with a request that has no token
  and no keys, only `X-Recitara-Challenge` with random text. The service refuses it with a `401`
  whose `X-Recitara-Proof` is the HMAC-SHA256 of that text under the token. Nobody else can say
  that, and only then does the client use the connection (`client/line.py`).

That exchange and `POST /api/quit` must keep their meaning in all versions: with them a newer
client replaces an older service.
