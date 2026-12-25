# Names and unusual words

How Recitara finds the words that a voice would stumble over, finds out how they are said, and
tells the voice. The reasons are in [decision 6](decisions/0006-sounds-beside-the-text.md).

The rule behind it: **a reader may say a word wrongly but never spells it out, unless the text
itself has somebody go letter by letter.** Both halves count, so
[letters meant as letters](#letters-meant-as-letters) are named with the same care.

```
book ─► finding ─► what the book says ─► language model ─► rules ─► words.json
        (rules)                          (asked once)                   │
                      the user, the series ─────────────► Lexicon ◄─────┘
                                                             │
        line ─► spoken form ─► SpeechRequest(text, sounds) ─► each engine in its own notation
```

## Which words: `analysis/words/finding.py`

A word is left alone if a dictionary of 100,000 words has it, or what it is made of: "unhappily",
"candlelight", "Watson's", "travelled". A second list holds 7,000 words of which ordinary books
are full; those are never touched whatever happens. What remains is listed:

- **names and other unknown words**, plurals and possessives counted with the word itself;
- **names the dictionary knows** but few books contain, because it is often wrong about them;
- **noises**: "Shh", "Brrr", "Aaargh"; words drawn out, "sooo";
- **initials** nobody knows. "FBI" is read letter by letter, "NATO" is not;
- **words with two readings**, place by place (`pronunciation/readings.py`): "read", "lead",
  "wind", "bow" and a dozen more. The words next to them settle three quarters of the places.

A word that another rule turns into something else ("Mr", "XII") never reaches a voice and is not
listed. Neither are letters that are meant as letters, and the attempts of somebody who stammers.
English books only: other languages have no list yet.

## How they are said

In this order; the first that knows decides.

| Who | `Basis` | Where |
|---|---|---|
| The user: phonetic script `/ʃɪˈvɔːn/`, our key `shih-VAWN`, or any spelling | `user` | project setting |
| An earlier book of the series, through its cast | as it was | `Cast.words` |
| The book: "it rhymes with …", "Drem (DRAY-em)" | `documented`, with the quotation | `sayings.py` |
| A language model, asked once per book | `inferred`, with a reason | `asking.py`, `prompts/words.md` |
| Noises: tried with the voices, so no model is asked | `inferred` | `pronunciation/exclamations.py` |
| Rules: well-known names the dictionary has wrong, Polish, Russian, Chinese and Greek spelling, a guess for spellings that follow no pattern | `inferred` | `pronunciation/suggesting.py` |
| Nobody: it looks regular, and the voice reads it by itself | `default` | `project/foretold.py` |

The guess comes from the dictionary: which sounds stand for which letters after which others
(`guessing.py`). `sayable.py` puts a neutral vowel where nobody could do without, so that *every*
string can be said. **Nothing that is not an abbreviation is ever spelt out**, and
`tests/unit/pronunciation/test_never_spelt_out.py` holds that for the test set and for heaps of
random letters.

**What is left to the voice.** Kokoro, Piper, eSpeak NG and Flite can tell beforehand how they will
read a word (`SpeechEngine.foretell`). People then see that reading in the list and not our guess:
"KEE-vuh" for Caoimhe, where we would have guessed "KOW-im-huh". If the two agree, the word is no
longer doubtful. If the voice would name letters, as Flite does with Nguyen, it is told our guess
after all, and the list says so.

**The language model** gets up to 240 words in two questions, those first where a mistake would be
heard most: frequent, a name, an odd spelling, a weak guess. With each go the sentence, who the
person is, and what the book says about the sound. It answers with phonetic script and, worked out
afresh, a respelling. Models write plain letters more reliably than phonetic signs, so where the
two disagree the word is marked as doubtful. A third question holds up to 400 places with words of
two readings; there the model only picks *a* or *b*. For *Dracula* (160,000 words) that was 240
words and 65 places: about 16,000 tokens in and 14,000 out.

## The notation: `pronunciation/sounds.py`

One phonetic notation for all accents, the one dictionaries for all English speakers use:
`hərˈmaɪəni`. `notations.accented` drops the r for British voices and the j of "tune" for American
ones. Models, engines and people write phonetic script in many ways; all are read. People see and
type a respelling (`respelling.py`), "her-MY-uh-nee", in which every sound has one spelling.

## Telling the voice

`SpeechRequest.sounds` lists the words of a line whose sound is known, with the place in the text.

| Engine | Gets | Tried |
|---|---|---|
| `kokoro` | its phonemes. The rest of the line is said as if a word stood there, so "the" is right before a vowel. | yes |
| `piper` | phonemes in double square brackets | yes |
| `espeak` | its own phoneme names in double square brackets | yes |
| `flite` | American phone names in an SSML tag | yes |
| `pico` | X-SAMPA in an SVOX tag | yes |
| `pocket` | a respelling in small letters with hyphens | yes |
| `qwen3`, `chatterbox` | the same respelling. Their makers document no way to give phonemes | a few words only |
| `system`, `openai-compatible` | the same respelling | no |
| `elevenlabs` | version 4: phonetic script between slashes; `eleven_flash_v2`: a tag; others the respelling. Version 3 takes phonemes only from a dictionary stored in the account | no, from the documentation |
| `gemini`, `openai` | the text as it is and a note in the direction: “Pronounce … as …”. Neither documents a better way | no |

Words with two readings go only to engines that take phonemes. The others read whole sentences and
usually know.

## How well it works

`tests/data/pronunciation` is the permanent test set: 191 words in sentences of our own, and 32
sentences for words with two readings. 115 words have a published reference (Wiktionary through
WikiPron, Wikipedia, or what the author said), 48 rest on our own judgement because we found
none, 16 were made up by a program together with their sounds, 4 are initials, and 8 are heaps of
letters that only have to be sayable. A word is *right* if nobody would call it mispronounced;
accents do not count (`pronunciation/likeness.py`).

    uv run python scripts/measure_pronunciation.py --engines kokoro flite

**What the voice means to say.** "Alone" is the engine as it was before. There was no key for a
language model, so a large one answered the questions by hand, through the *relay* provider, before
the references were gathered. Two things flatter the last column: the same model had helped to
choose the words, and it had seen the references of 43 of them while the sources were checked. It
did not know the sounds of the made-up words.

| Kokoro, Piper, eSpeak NG (one phoneme stage) | alone | rules | language model |
|---|---|---|---|
| spelt out, of 191 | 24 | **0** | **0** |
| right, all | 49 % | 63 % | 96 % |
| right, published references only | 47 % | 54 % | 95 % |
| sounds wrong, all | 18 % | 12 % | 2 % |
| names (123) right | 39 % | 50 % | 96 % |
| noises (16) right | 31 % | 94 % | 94 % |
| made-up words (16) right | 68 % | 88 % | 100 % |
| two readings, of 32 | 19 | 27 | 31 |

The one noise that is not as in its reference is wrong on purpose. "Shh" is no bare "ʃ" but "ʃʌʃ":
voices swallow a consonant that stands alone, and "“Shh!” said Ann" was heard as "She said Ann"
from all five that were tried.

| Flite | alone | rules | language model |
|---|---|---|---|
| spelt out, of 191 | 29 | **0** | **0** |
| right, all | 36 % | 55 % | 93 % |
| sounds wrong, all | 26 % | 12 % | 2 % |

**What is heard.** The real recordings, transcribed by the recogniser of the checks and turned
back into sounds. A recogniser that does not know a name writes something near it, so even a
perfect recording gets some "sounds wrong"; what counts is the difference between the columns.
Kokoro said all words, the others every third.

| Heard from | alone: letters | wrong | rules: letters | wrong | model: letters | wrong |
|---|---|---|---|---|---|---|
| Kokoro, 183 words | 12 | 24 % | **0** | 18 % | **0** | 13 % |
| Kokoro, the 61 words of the others | 5 | 19 % | 0 | 13 % | 0 | 8 % |
| Piper, 61 | 3 | 28 % | 0 | 24 % | 0 | 21 % |
| Flite, 61 | 4 | 33 % | 0 | 27 % | 0 | 22 % |
| Pico, 61 | 0 | 27 % | 0 | 28 % | 0 | 25 % |
| eSpeak NG, 61 | 4 | 39 % | 1 | 41 % | 0 | 36 % |

"Letters" are transcripts with letters in place of the word. The one that remains with the rules was
given to the voice as a word: "Quantuvez" from eSpeak NG was heard as "C1-2-M". Pico and eSpeak NG
gain little that a recogniser can hear.

So without a language model nothing is spelt out any more, but half of the difficult names are
still only guesses. Nine words of the set are among the 33 names in `data/corrections.txt`; they
account for up to 5 points of the 63 %.

**The large local voices** take from 15 seconds to several minutes a sentence here, so only a few
words were tried, too few for more than a hint. Chatterbox, 8 words: 26 % of the sounds wrong as
written, 21 % respelt. The respelling helped with words it did not know ("Pfft", "Tadhg")
and did harm to names it knew ("Siobhán", "Oaxaca"). Qwen3, 3 words: 47 % and 8 %, and
"Pfft" was named as a letter until it was respelt. So with a voice that takes no phonemes, a word
that fails the check by ear is tried again as it is written.

**A real chapter.** Chapter I of *Dracula* (5,700 words) from analysis to audio, with Kokoro and the
answers of the language model. The list has 55 words of this chapter; 35 of them, and 9 words with
two readings, were told to the voice. By itself it would have meant to say 16 of the 35 differently:
"BYOO-kuh-vin-uh" for Bukovina, "SHEEK-leez" for Szekelys, and "vlkoslak" with its first two
letters named. The recording has 244 lines in 34 minutes. All 92 places with a told word passed the
check by ear, "Volkyslak" and "Kalesh" for calèche among them. Seven lines have a remark, none about
such a word, and none failed. Then we had "Bistritz" said another way: 5 lines were recorded again,
the ones that have it, in two minutes instead of an hour.

**Guessing.** Of dictionary words kept from it, the letter model gets 71 % completely right and
93 % of the sounds. Of 2,500 names that Wiktionary has and the dictionary does not, it gets 50 %,
eSpeak 53 %; that is why regular-looking names are left to the voice. On the names they claim, the
rules for Polish, Russian, Chinese and Greek spelling got 58, 36, 48 and 56 % right where the guess
had 37, 19, 24 and 20 %. German, French, Italian, Spanish and Welsh rules were no better than the
guess and were thrown away.

## Letters meant as letters

`pronunciation/lettering.py` finds them in every line: "V, G, V", "S-i-o-b-h-á-n", "A B C", "Ps and
Qs", "the MPs", "an A", "from A to Z", "the USA". It knows 'As he spoke', 'Ms Keller', 'NATO', 'à la
carte', 'D-Day' and 'the 1920s' for what they are. Voices name most letters by themselves, so they
are told only what they get wrong: plurals ("pee ess" for "Ps"), 'A' among other letters, letters
with an accent, which lose it, and initials with a vowel, because eSpeak NG makes "ick" of IQ and
"imka" of YMCA. Voices that take only text get "P's" for "Ps".

**Stammering** is no spelling either. "N-n-no" is "nuh-nuh-no", with the sounds of the letters; the
word itself is left as it is. If that does not come out well, the second attempt says "no".

`scripts/measure_letters.py` says the 63 sentences of `letters.tsv` twice, as they stand on the page
and with what a production adds, and counts those in which everything was heard as it should be:

| Heard from | letters, alone | letters, told | words that look like letters | stammering, told | after a second attempt |
|---|---|---|---|---|---|
| Kokoro | 34 of 42 | 41 of 42 | 11 of 11 | 6 of 10 | 10 of 10 |
| Piper | 30 of 42 | 40 of 42 | 11 of 11 | 8 of 10 | 10 of 10 |
| Pico | 31 of 42 | 35 of 42 | 11 of 11 | 8 of 10 | 10 of 10 |
| Flite | 26 of 42 | 33 of 42 | 11 of 11 | 6 of 10 | 10 of 10 |
| eSpeak NG | 22 of 42 | 33 of 42 | 7 of 11 | 9 of 10 | 10 of 10 |

No voice named the letters of a word. What is missing from the older voices are mostly letters that
the recogniser misunderstood ("free hours" for "three Rs"). An attempt such as "wuh" is often heard
as "will" or "well". Then the second attempt says the word without it, so some stammers get lost.

## Checked by ear

After recording, every word whose sound was told is checked: by its sounds, not by its spelling.
If letters were named or the word was garbled, the line is tried again with the respelling instead
of phonemes, and if that does not help either, the report says which word it was. How, and what
that finds and does not find, is in [validation.md](validation.md#names-and-unusual-words).

## The list

`project/words.py` makes one list of all this for people: the word, how it is said, how we know,
whether it is doubtful (confidence below 0.6), how often it occurs, and the sentence of its first
place. First comes what is likely to be heard wrong most often: how doubtful a word is, times how
often the book has it. So a main character's name stands above a word of dialect that occurs once.
What the user has decided comes last. A word is heard from the narrator, in its sentence or
alone, also in a way that is only being tried.

- `GET /api/projects/{id}/words`, `PATCH …/words`, `POST …/words/hear`; `client.words()`,
  `change_word()`, `hear_word()`
- `recitara words PROJECT`, see [cli.md](cli.md#names-and-unusual-words)
- in the window, "Pronunciation" above the script. While the list is open nothing changes its place,
  so a word that was just corrected does not run away

What the user types is kept as typed in the project's `pronunciations`. Three ways are understood:
phonetic script between slashes, syllables with the stressed one in capitals, and any spelling. The
first two are sounds and reach the voice as such; a free spelling replaces the word in what the
voice is given. Only chapters with the word have to be recorded again, and in them only the lines
that have it: the key of a stored line contains the sounds in it.

A project from before there was a list gets one by rule when somebody first asks for it.

## Changing things

- **A cue for a word with two readings**: `data/readings.toml`.
- **A name the dictionary has wrong**: `data/corrections.txt`.
- **The dictionary**: `scripts/build_pronunciation_data.py` builds `data/english.xz` in five
  minutes. `data/common.txt` and `data/names.txt` are words and names that turn up in many of
  twenty public-domain novels; `--texts FOLDER` counts them anew.
- **A prompt**: raise its version and measure again.
