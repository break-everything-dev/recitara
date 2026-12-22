# Rendering

How a script becomes a mastered chapter, where the numbers live, and what to change when
something does not sound right. The code is in `src/recitara/render` (what happens when)
and `src/recitara/audio` (what is done to the sound).

## Signal flow

```
script ─► utterances ─► engine ─► trim ─► shaping ─► delivery ─► check ─► cache
          utterances.py           activity  + nuance   effects    (retry)  cache.py
                                                                             │
             ┌───────────────────────────────────────────────────────────────┘
             ▼
          pauses ─► timeline ─► soundstage ─► mix ─► master ─► ch-NNN.flac + report
          pauses.py  timeline.py  beds, cues   mixing  mastering
```

1. **Utterances.** Segments are divided at sentence ends, short sentences are joined with
   their neighbours (below 45 characters, up to 170), long ones are cut at the strongest
   punctuation mark near the middle. Utterances are offsets into the chapter;
   `verify_utterances` proves that they cover every segment exactly once. In a full cast a
   take never contains two speakers. A single reader reads across quotation marks, because
   people do.
2. **Takes.** Each utterance is spoken, brought to 48 kHz, trimmed, shaped into the
   character's voice, given its nuance and the delivery the engine could not do itself, all
   in one pass, and checked. A
   failed take is repeated with another seed, then in shorter pieces; the best one is kept
   and its verdict goes into the report. A line the engine refuses altogether fails the
   chapter, after everything else has been recorded.
3. **Cache.** A take is stored as 24-bit FLAC under a hash of everything that shapes it.
   Raise `PIPELINE_VERSION` in `cache.py` whenever a code change alters how takes sound.
   Levels, pauses and background are applied later, so changing those re-records nothing;
   raise `MIX_VERSION` in `mastering.py` instead, and finished chapters count as outdated.
   A take that cannot be read counts as missing. `ClipReport.take_id` names one recording:
   it stays the same until that line is really recorded again.
4. **Mix and master.** Mixed in blocks of ten seconds straight into the finished file, with
   a look-ahead true-peak limiter on the way, so neither memory nor temporary files grow with
   the length of a chapter.

## Levels

Everything is relative to an ordinary line of speech, which is 0 dB. That line is set so
that a usual chapter comes out at `output.loudness_lufs` (−19 LUFS, measured after
BS.1770-4), with peaks below `output.peak_dbtp` (−3 dBTP). It is the voice that is
constant, not the chapter: one that is mostly whispered measures lower, and the narrator is
equally loud in both.

A production with the soundscape switched on is stereo throughout, otherwise mono
throughout. Players send mono to both ears, which would make single mono chapters 3 dB
louder than their neighbours.

| What | Level | Where |
|---|---|---|
| Ordinary line, any voice | 0 dB | `timeline.py` |
| Whisper / soft / loud / shout | −7 / −3 / +1.5 / +3 dB (plain style: half) | `timeline.py` |
| Differences between lines of one voice | 35 % survives, at most ±2 dB | `timeline.py` |
| Scene bed | `bed_level` 0.05 = −26 dB; several beds share it | settings, `beds.py` |
| Cue at its peak | `cue_level` 0.5 = −6 dB | settings, `soundstage.py` |
| Background while words are spoken | at most 10 dB below that very line | `CLEARANCE_DB` |
| Room around a character | −18 to −25 dB, by room | `audio/rooms.py` |
| Air in the pauses | −65 dBFS | `audio/noise.py` |

Beds are measured by integrated loudness, single events by their loudest 400 ms. The
renderer measures every asset itself, so a library that normalises differently does no harm.

## Nuance

A speech engine reads every sentence as if it were the only one. `nuance.py` decides how
each take departs from that. Measured on volunteers reading *The Canterville Ghost* and
Sherlock Holmes, compared with the engine left alone:

| | People | Engine alone | What we do |
|---|---|---|---|
| Height from sentence to sentence | SD 0.9–1.7 semitones | 0.4–0.6 | chance, SD 0.8; first sentence of a paragraph +0.6, last −0.6 |
| Loudness from sentence to sentence | SD 0.5–1.5 dB | 0.3 | chance, SD 0.7; +0.4 down to −0.4 over a paragraph |
| Speed | varies by 16–21 % | 10–15 % | chance, SD 6 % |
| Fall within a phrase | 1–4 semitones, SD 3–5 | 6, always | 2 to 6 less before a breath; 2.5 less at the end of a sentence if the paragraph goes on; chance, SD 2 |
| Phrases with the same tune | 11–36 % of pairs | 91 % | 55 % |
| “…,” said he | 14–30 % faster, 1–7 dB quieter, lower | slower, louder, higher | 20 % faster, −2.5 dB, −1.5 semitones, voice kept up |
| A sentence in two takes | – | ends as if finished, starts anew | end +4.5, start −3.5 semitones |

`melody.py` draws the curve, phrase by phrase, once the recording and its breaths are
known. Characters vary 30 % less than the narrator, plain style 40 % less than dramatic. The nuance
is seeded and part of a take's key. `ProductionSettings.variation` scales it; 0 switches it
off, and the variation of the pauses with it.

## Pauses

Base values are `PauseSettings`; their defaults follow the same readers. Around them pauses
are spread like people's: a tenth is shorter than three quarters of the usual, a tenth longer
than a third more. Pauses within a sentence vary less. All pauses get shorter around angry,
frightened, tense, shouted or panted lines and longer around solemn, sad or tender ones,
within 0.6 to 1.5 times.

| Between | Seconds by default |
|---|---|
| Speech and its tag: “Go,” said he | 0.19 |
| “Go!” cried he | 0.22 |
| A tag and the rest of the speech | 0.24 after a comma, 0.46 after a full stop |
| Sentences | 0.58 (after an ellipsis 0.78) |
| A sentence cut because of its length | 0.17 at a comma, 0.32 at a semicolon or dash |
| Turns of dialogue | 0.75; 0.53 if both lines are short |
| Narration and a new paragraph of dialogue | 1.0 |
| Paragraphs | 1.2; verse and letters 1.4 |
| Scenes without a break in the text | 1.7 |
| Scene break in the text | 2.4 |
| After a heading / between two headings | 1.6 / 0.88 |
| Before the first word / after the last | 0.5 / 2.5 |

A listener hears about 0.1 s more than this, because voices fade in and out.

## Background sound

- A **bed** plays for the whole scene and crossfades with the next over 3 s. If the next
  scene has the same sound, it simply goes on.
- A **cue** for a sound that is already there makes the bed swell: it rises while the words
  are said (0.3 to 0.8 s), peaks as they end, holds for a second and settles over 3 s.
- A cue for anything else plays that sound once. It strikes just before the end of the
  phrase. Something that goes on, like rain, comes and goes the way a bed swells.
- While words are spoken, all background together stays 10 dB below that line, so a cue in
  the middle of a sentence reaches about 0.3 instead of 0.5. The full level comes out in the
  pause; a pause within 1.5 s of the mention is lengthened for it, up to 1.2 s.
- The same sound twice within 6 s is one longer swell, of ten seconds at most. Different sounds keep 3.5 s apart,
  and there are never more than six cues in a minute. Surplus cues are left out.
- The moment of a word comes from the recogniser. Without one it is estimated from the
  letters, the punctuation and the silences in the take.
- Plain style keeps the beds and leaves out all cues.

The narrator is always dry and in the middle; only characters are placed in the scene's
room. A single reader is in no room at all.

## Voices and effects

`apply_shaping` moves pitch, formants and tempo independently by pitch-synchronous
overlap-add. Up to about ±4 semitones of pitch and ±3 of formants it is hard to tell from
an untouched voice; beyond that it becomes a character voice, which may be what you want.

`apply_delivery` only does what `EngineCapabilities` says the engine cannot. A whisper
replaces the vocal folds by noise in the outline of the same mouth. Panting, sobbing,
sighing and yawning add breaths in the pauses, never over words. Laughter and coughs are not
synthesised: they would sound false, so the line only takes on a little of the colour.

## Tuning

| It sounds … | Try |
|---|---|
| rushed or slow between lines | `PauseSettings`, or the factors at the top of `pauses.py` |
| as if the background were missing | `bed_level` 0.07 to 0.1 |
| as if cues did not come through | check that a pause follows the phrase; lower `CLEARANCE_DB` with care |
| busy | `_APART_S` and `_PER_MINUTE` in `cues.py` |
| too theatrical | the tables at the top of `audio/effects.py`, or plain style |
| choppy narration | raise `_SHORT` in `utterances.py` |
| monotonous, or restless | `variation` up or down; the table at the top of `nuance.py` |
| as if words were skipped | lower the engine's `max_chars` or `_COMFORTABLE` |
