# Checking the recording against the page

Every clip gets two independent checks. `check_clip` returns both, and the worse one counts.

| Check | Question | Needs |
|---|---|---|
| Audibility | Is there a clear voice at a sensible level and speed? | nothing |
| Transcript | Does it say what is written, all of it, once? | the `asr` extra (faster-whisper) |

`FAIL` means "record it again", `WARN` "a person might want to listen", `SKIPPED` "nobody
checked": without a recogniser the transcript check is skipped and says so, with a match of 0.

## Audibility

Levels are measured on the parts where somebody speaks. A clip fails if it is silent, very
faint, clipped, off centre, a steady noise, has a hole of more than 2.5 s, or takes far more
or less time than its letters need. The limits are wide enough for a slow old man and a hasty
child. `quiet=True` accepts a whisper.

## Transcript

1. **Same form.** `speechtext.to_words` turns page and transcript into comparable words: "£50,000"
   and "50,000 pounds", "colour" and "color" become the same.
2. **Alignment.** Identical words are paired first. What lies between them is compared by
   *sound*, across word boundaries: "Eleanore de Canterville" was heard as "Elaine or Dick
   Canderville", and that is fine. The phonetic rules are our own (`validation/phonetics.py`).
3. **Judgement.** Single odd words are forgiven. These are not: a missing word that carries
   meaning, two missing words of any kind, a missing ending, a repeated phrase, three extra or
   three garbled words in a row, a word that sounds nothing like the one on the page.
   Exclamations of up to three words are judged leniently, because "Oh!" is often heard as
   "Ugh": they fail only for silence, repetition or a different sentence.
4. **The clock.** The words are laid over the sound. If "with" lasts a second, something is
   hidden in it, usually a phrase said twice. Words "heard" after the voice has stopped are
   the recogniser's invention and are ignored.

The recogniser is never told what to expect. With the text as a hint it would confirm it.

## Names and unusual words

A recogniser that has never met Siobhán writes "Shivawn", and that is right; "S. H. H." for "Shh"
is wrong, although the letters are the same. So for a word whose sound the voice was told
(`SpeechRequest.sounds`), spellings are not compared. `validation/by_ear.py` finds what was heard
in its place, turns that back into sounds with the dictionary and the letter model of
[pronunciation](pronunciation.md), and holds them against the sounds that were meant. A word that
was named letter by letter, or of which more than 60 % of the sounds are wrong, is a `FAIL`; more
than 45 % is a `WARN`. Then the word counts as said for the transcript check above, whatever its
spelling. `ClipReport.words` keeps what was meant and what was heard.

After a `FAIL` the next attempt goes the other way: the respelling in the text instead of
phonemes, or, with a voice that takes no phonemes, the word as it is written. If no attempt passes,
the best one is kept and the line is shown to the user with the word, how it should sound and what
was heard.

**Letters that are meant as letters** are found in the line and in the transcript, and count as the
same however they are written: "V, G, V, O, K" may come back as "VGVOK", "V.G.V.O.K." or
"V-G-V-O-K", and "Ps" as "P's" or "peas" (`validation/on_purpose.py`). "PS" is wrong, because it is
the name of another letter, and so is "cat" for "C-A-T". Of a **stammer** the word has to come out
at last. "No, no, no", "N-n-no" and plain "no" are all right for "N-n-no"; "None on ill" is not.

The limits are wide because the recogniser is no phonetician. Judged on the words of the
[test set](pronunciation.md#how-well-it-works) as Kokoro says them, with and without being told:

| The voice said | Words | FAIL | WARN | PASS |
|---|---|---|---|---|
| the right sounds, as told | 160 | 2 | 3 | 155 |
| letters | 19 | 14 | 1 | 4 |
| something with more than 40 % wrong sounds | 18 | 8 | 3 | 7 |
| something with fewer wrong sounds | 54 | 1 | 3 | 50 |

So this finds letters and garbled words. **It does not find a wrong vowel or a wrong stress**, and
a name that was guessed wrongly and said as guessed passes. That is what the list of
[names and unusual words](pronunciation.md#the-list) is for.

## Who checks the rules?

The transcript is compared with the *spoken form* of a line, because the voice was asked to say
"Mister", not "Mr.". That left a hole: a wrong rule vouched for itself. "A decent chap. I liked
him" was read as "a decent chapter I liked him", and the check agreed.

`validation/rewrites.py` closes it. It compares the page with the spoken form without knowing the
rules: a word may only be replaced if it is no word at all ("Mr"), goes with a number ("No. 5") or
with a name ("Col. Mustard"). Anything else becomes a `WARN`, and `ClipReport.rewrites` says which
word was replaced by what. We chose this over accepting either form in the transcript, because
that would have let the wrong word pass as well.

Over 28 Gutenberg novels it raises one alarm, on leftover markup. With the rules as they were
before, it finds exactly the words they got wrong.

5. **Doubt.** What is left are remarks (`WARN`). A remark is dropped if the recogniser itself did
   not believe the odd words (confidence below 0.5), unless it understood nothing of the line.

## Why the small model

`auto` means `base.en`, on every machine. The bigger `small.en` transcribes better and checks
worse: it knows English so well that it repairs what it hears. It left out repeated phrases and
filled in words that had been cut from the recording.

The same 93 faithful and 149 damaged clips, judged by the same rules:

| | `base.en` | `small.en` |
|---|---|---|
| faithful clips rejected | 1 | 0 |
| damaged clips rejected | 146 | 138 |
| of 10 repeated phrases, noticed | 9 | 5 |
| speed on the test machine | 0.13 × real time | 0.47 × real time |

Speed is processing time divided by the length of the audio, on two CPU cores shared with other
work. An hour of audio takes about eight minutes to check with `base.en`.

**A second opinion from `small.en`** on every doubtful line was tried and not adopted. On 410
lines of real productions it would have silenced 6 of 23 remaining alarms, mostly in long lines, and
only if it may not judge missing or extra words; it hid two more of the 36 dropped words, needs
0.5 GB of memory more and three seconds for each question. For one-word lines, where most alarms
are, it hears no better.

## Where the model comes from

`validation/model_files.py` lists every model we know with the revision that is fetched from
huggingface.co, and for `base.en`, `base` and `small.en` the digest of each file as well. Those three
go into `models/listening`; a copy that the library behind them (faster-whisper) has kept from before
goes on being used. The library fetches the others, at our revision but without comparing digests,
and any other repository or folder that a setting names, as it finds it. A recording fetches the
model before it begins, `recitara download listening` at any time.

To renew a revision, take `sha` from `https://huggingface.co/api/models/REPOSITORY`, the digests from
`…/tree/main` (`lfs.oid`; `sha256sum` for the small files), and measure again as described below: a
model that hears differently shifts the thresholds.

## How well it works

Measured on clips of *The Canterville Ghost*: 175 different lines, read by Kokoro and Piper in
104 voices, then damaged by cutting and splicing the sound, or by changing a word of the text.
"Processed" clips are faithful ones with the pitch moved by up to 19 %, or soft and noisy.

| Clips | Number | FAIL | WARN | PASS |
|---|---|---|---|---|
| **faithful** | 175 | 1 | 8 | 166 |
| **faithful, processed** | 84 | 0 | 2 | 82 |
| phrase of 2, 3 or 5 words dropped | 57 | 57 | 0 | 0 |
| ending cut, from one word up | 43 | 43 | 0 | 0 |
| phrase of 4 words repeated | 30 | 28 | 0 | 2 |
| whole line repeated | 32 | 32 | 0 | 0 |
| one word replaced | 54 | 51 | 3 | 0 |
| garbled in the middle | 18 | 18 | 0 | 0 |
| babble or other speech at the end | 36 | 36 | 0 | 0 |
| another text | 25 | 25 | 0 | 0 |
| silent, noise only, long gap, clipped | 76 | 76 | 0 | 0 |
| one word dropped in the middle | 36 | 23 | 6 | 7 |

So 0.4 % of good clips are rejected (and simply recorded again), and 98.7 % of gross faults are.
**The weak spot is a single word missing from the middle of a sentence**: one in five slips
through, because the recogniser fills it in.

These figures flatter a little, because the rules were tuned on two thirds of the clips. The
last third was scored once before anything else was changed: 1 of 78 faithful clips rejected,
95 of 99 gross faults rejected and 2 more flagged, and of 12 single dropped words 6 rejected
and 3 flagged. The corrections since then were checked against all clips.

In real productions (410 lines, Piper and Kokoro, many of them two-word tags such as "asked Nell")
the share of lines somebody is asked to listen to fell from 9.5 % to 5.6 % with rule 5 and better
phonetics. Of lines with up to three words it is 14 %: short clips are simply hard to understand.

Not covered: recordings after heavy voice shaping, real whispering, other languages than English
(the phonetic rules and the list of unstressed words are English), and running on a GPU.

## Changing a threshold

`tests/unit/data/transcripts.json` holds what `base.en` really wrote for these clips.
`test_recorded_transcripts.py` replays it in a second and fails if a change lets more faults
through or raises more false alarms. `uv run pytest -m models` tries the real thing: it needs
the Piper voice `en_GB-vctk-medium` in the models folder.
