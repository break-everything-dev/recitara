# Casting

From "what the book says about a person" to "this voice, at this point in the book".

```
Character ──design_voice──► VoiceDesign ──assign_voices──► EngineVoice ──voice_for──► a line
 traits, summary            in words, with reasons         per engine, stored in the cast
```

## Designing a voice

`design_voice` fills in only what the book, the analysis or the user left open
(`Basis.DEFAULT`). Everything it adds is `INFERRED`, carries a reason that quotes its source
(*Inferred from ‘in a low, mysterious voice’ (speech style)*) and, where the clue was a
documented trait, the evidence for it.

| Attribute | Comes from, in this order |
|---|---|
| gender | a vote: titles in the name count most, then kinship and occupation, first names, pronouns |
| age | a number ("a girl of fifteen", "in his fifties"), then words ("elderly", "schoolboy"), then the name ("Old Joe"), then the title |
| pitch, pace, energy | the sum of all clues, the strongest in full, the second by half, and so on; age adds its share |
| timbre | up to three words that do not contradict each other |
| accent | nationality or region, or a British title of nobility |

The clues are tables in `casting/clues.py`. Disagree with a decision? Change a row there.

A few rules keep the plot out of the voice:

- Nouns count only where they say who somebody **is**: "the housekeeper, *who warns them of
  the ghost*" is not a ghost. Similes do count: "talks *like an oracle*".
- "Deep", "high", "clear" and the like count only next to a word about speaking.
- "Not at all shy" is not shy.

If nothing is known, the design says so. Gender then stays *neutral*, which engines read as
"no preference: take whoever stands out best". Age, pitch and timbre are spread a little by a
hash of the character's id, so that three nameless servants are not triplets. The narrator
defaults to a warm, unhurried adult.

## Handing out voices

`assign_voices` works in order of importance: whoever tells the story, then main, supporting
and minor characters by number of lines, then groups. Every voice already in use is passed to
the engine as `taken`, so it can keep its distance.

- Existing voices are kept. `force` replaces them, except locked ones.
- `only` plus `force` also avoids the voice the character had: asking for another voice and
  getting the same one would be silly.
- Every character has a seed of their own, derived from the production's seed and their id.
  Adding a character does not reshuffle the others.
- A first-person narrator gets no voice; the character who tells the story lends theirs.
  `needs_voice` tells who has to have one.
- Characters who never speak are cast last and do not count as taken.

### Phases of a life

Each phase is cast from its own design with the character's own seed. If the engine works
with blends of base voices, 40 % of the usual voice is mixed into each phase, so the child
and the old woman are recognisably one person.

The convention: `EngineVoice.params["blend"]` maps names of base voices to weights that add
up to 1. An engine that uses this key gets related phases and smooth glides for free.

### Glides

A phase with `glide` is approached gradually from the start of the previous phase. Shaping,
blends and parameters that are fractions (`"speed": 0.95`) are interpolated; anything else (a
cloned recording, a speaker number, a cloud voice id) switches half way. `voice_for` sees one paragraph at a time and does not know how long chapters are. Within
one chapter it counts paragraphs. Across chapters it assumes each is half over after 40
paragraphs and approaches its end ever more slowly. The voice therefore never moves backwards
and always arrives on time, but in very short or very long chapters it moves unevenly.

## From book to book

`export_cast` writes `*.cast.zip`: `cast.json` plus the recordings that cloned voices need
(`params["reference_audio"]`). A bare `cast.json` can be imported too, unless it relies on
recordings. Archives may come from strangers: recordings are stored under a hash of their
contents, never under the name the archive gives them; sizes are limited while reading, not
believed; anything that is not audio is refused.

`cast.json` names recordings relative to the project (`voices/…`) or to the models folder
(`models:voices/…`), so projects can be renamed and moved. In memory the paths are absolute, as
engines need them: `with_located_recordings` and `with_portable_recordings` convert when the
project reads and saves.

`merge_cast` pairs people by id, then by name or alias, then by name without title. The last
step only counts if exactly one person on each side fits: "Mrs. Otis" is "Lucretia Otis" unless
there is also a Virginia. Doubtful cases are left alone and named in the report.

| Report | Meaning |
|---|---|
| `reused` | same person, same voice |
| `new_voice` | same person; `reuse_voice` is off, or they have clearly aged (the note says from what to what) |
| `added` | new in this book |
| `kept` | left as it was: a voice the user locked for this book, or somebody who is only in the earlier one |

Decisions worth knowing:

- **People who are not in this book are not added.** They would compete for distinct voices
  without ever speaking. Keep the cast file of each book and import several, one after
  another. The exception is a cast that is still empty: it takes everybody, so that the
  analysis knows whom to expect.
- **Evidence does not travel.** A quotation from another book cannot be looked up in this one,
  so documented facts become inferred ones whose reason names the book and the quotation.
- **Who tells the story does not travel.** Watson may narrate one book and only appear in the next.
- **Phases do not travel.** From a life told in phases, the voice closest to the character's
  age in the new book is used; if that is unknown, the last one. If the new book has phases
  itself, the returning voice is used in those it fits, and the others are cast to match it.
- **"Clearly aged"** means four years or more for a child, and for adults at least twelve
  years and 40 % of the younger age. Ages that were only guessed do not count. The new voice
  keeps gender, accent and timbre.
- If a stand-in was already given the voice of somebody who returns, the stand-in loses it.
