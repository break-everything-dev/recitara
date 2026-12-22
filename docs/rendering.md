# Rendering

How a script becomes a mastered chapter, where the numbers live, and what to change when
something does not sound right. The code is in `src/recitara/render` (what happens when)
and `src/recitara/audio` (what is done to the sound).

## Signal flow

```
script ─► utterances ─► engine ─► trim ─► shaping ─► delivery ─► check ─► cache
          utterances.py           activity  shaping    effects    (retry)  cache.py
                                                                             │
             ┌───────────────────────────────────────────────────────────────┘
             ▼
          pauses ─► timeline ─► soundstage ─► mix ─► master ─► ch-NNN.flac + report
          pauses.py  timeline.py  beds, cues   mixing  mastering
```

1. **Utterances.** Segments are divided at sentence ends, short sentences are joined with
   their neighbours (below 70 characters, up to 260), long ones are cut at the strongest
   punctuation mark near the middle. Utterances are offsets into the chapter;
   `verify_utterances` proves that they cover every segment exactly once. In a full cast a
   take never contains two speakers. A single reader reads across quotation marks, because
   people do.
2. **Takes.** Each utterance is spoken, brought to 48 kHz, trimmed, shaped into the
   character's voice, given the delivery the engine could not do itself, and checked. A
   failed take is repeated with another seed, then in shorter pieces; the best one is kept
   and its verdict goes into the report. A line the engine refuses altogether fails the
   chapter, after everything else has been recorded.
3. **Cache.** A take is stored as 24-bit FLAC under a hash of everything that shapes it.
   Raise `PIPELINE_VERSION` in `cache.py` whenever a code change alters how takes sound.
   Levels, pauses and background are applied later, so changing those re-records nothing.
4. **Mix and master.** Mixed in blocks of ten seconds, so memory does not grow with the
   length of a chapter. The mix goes to a temporary file, is measured, then gets its gain
   and a look-ahead true-peak limiter.

## Levels

Everything is relative to an ordinary line of speech, which is 0 dB. The master puts the
chapter at `output.loudness_lufs` (−19 LUFS) with peaks below `output.peak_dbtp`
(−3 dBTP), measured after BS.1770-4.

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

## Pauses

Base values are `PauseSettings`. All pauses vary by ±10 % (seeded, so a repeated render is
identical), get shorter around angry, frightened, tense, shouted or panted lines and longer
around solemn, sad or tender ones, within 0.6 to 1.5 times.

| Between | Seconds by default |
|---|---|
| Speech and its tag: “Go,” said he | 0.16 |
| “Go!” cried he | 0.19 |
| A tag and the rest of the speech | 0.14 after a comma, 0.26 after a full stop |
| Sentences | 0.35 (after an ellipsis 0.47) |
| A sentence cut because of its length | 0.14 at a comma, 0.23 at a semicolon or dash |
| Turns of dialogue | 0.4; 0.28 if both lines are short |
| Narration and a new paragraph of dialogue | 0.6 |
| Paragraphs | 0.7; verse and letters 0.8 |
| Scenes without a break in the text | 1.2 |
| Scene break in the text | 2.0 |
| After a heading / between two headings | 1.4 / 0.77 |
| Before the first word / after the last | 0.5 / 2.5 |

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
room. A single reader is in no room at all. A chapter without background and rooms is
written in mono.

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
| as if words were skipped | lower the engine's `max_chars` or `_COMFORTABLE` |
