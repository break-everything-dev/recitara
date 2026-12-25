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
| Beds and swells while words are spoken | at most 10 dB below that very line | `CLEARANCE_DB` |
| A single strike while words are spoken | at most 6 dB below it | `STRIKE_CLEARANCE_DB` |
| Room around a character | −18 to −25 dB, by room | `audio/rooms.py` |
| Air in the pauses | −65 dBFS | `audio/noise.py` |

Beds are measured by integrated loudness, single events by their loudest 400 ms. The
renderer measures every asset itself, so a library that normalises differently does no harm.

## Nuance and melody

A speech engine reads every sentence as if it were the only one. `nuance.py` decides how
each take departs from that; `melody.py` draws the pitch curve once the recording is there.
Measured on volunteers reading *The Canterville Ghost* and Sherlock Holmes, compared with
Kokoro left alone:

| | People | Engine alone | What we do |
|---|---|---|---|
| Phrases with the same tune | 11–36 % of pairs | 88 % | 39 % |
| Fall within a phrase | 1–4 semitones, SD 3–5 | 6, always | see below |
| Height from sentence to sentence | SD 0.9–1.7 semitones | 0.2–0.6 | chance, SD 0.6; first sentence of a paragraph +0.6, last −0.6 |
| Loudness from sentence to sentence | SD 0.5–1.5 dB | 0.3 | chance, SD 0.8, at most ±1.6 |
| Speed | varies by 16–21 % | 10–15 % | chance, SD 6 %, at most ±12 % |
| “…,” said he | 14–30 % faster, 1–7 dB quieter, lower | slower, louder, higher | −2 dB; 20 % faster and −1.5 semitones unless the engine `speaks_in_context` |
| A sentence in two takes | – | ends as if finished, starts anew | the first part stays level, the second starts 3.5 semitones lower |

For each phrase (between silences of 0.15 s) the natural change from start to end is
measured, a change is drawn from what people do (−2 ± 3.2 semitones, −5 ± 2.5 for the last
phrase of a sentence), and the phrase is moved towards it over its last 60 %. A little
chance goes into its start and its middle. The last phrase of a paragraph is left to fall.
Verse, headings and tags are left alone.

How far it is moved depends on the engine: `EngineCapabilities.melody_sameness` says how
alike its tunes are. 1 (Kokoro) means 90 % of the way, the default of 0.5 (Piper was
measured there) half of that. An engine that varies its melody by itself should say so.
Stronger is not better: every step costs a little of the voice's naturalness.

`ProductionSettings.variation` scales all chance; 0 switches this section off. Plain style
gets 60 % of it. Everything is seeded and part of a take's key.

## Context

Engines that listen get the text around a line in `previous_text` and `next_text`, in spoken
form (`context.py`). For the narrator that is the page, quoted words included, so that
“Go,” *said he,* “and hurry!” can be said as one sentence. A character is only told its own
line right before or after. Headings stand alone.

## Pauses

Base values are `PauseSettings`; their defaults follow the same readers. Around them pauses
spread like people's: `exp(N(0, 0.28))`, between 0.6 and 1.7 times. They get shorter around
angry, frightened, tense, shouted or panted lines and longer around solemn, sad or tender
ones, within 0.6 to 1.5 times.

| Between | Seconds by default |
|---|---|
| Speech and its tag: “Go,” said he | 0.27 |
| “Go!” cried he | 0.33 |
| A tag and the rest of the speech | 0.33 after a comma, 0.45 after a full stop |
| Sentences | 0.6 (after an ellipsis 0.81) |
| A sentence cut because of its length | 0.18 at a comma, 0.33 at a semicolon or dash |
| Turns of dialogue | 0.6; 0.42 if both lines are short |
| Narration and a new paragraph of dialogue | 1.0 |
| Paragraphs | 1.15; verse and letters 1.3 |
| Scenes without a break in the text | 1.6 |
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
- While words are spoken, beds and swells stay 10 dB below that line, so a swell in the
  middle of a sentence reaches about 0.3 instead of 0.5. The full level comes out in the
  pause; a pause within 1.5 s of the mention is lengthened for it, up to 1.2 s. A sound that
  is over in a moment, such as thunder, may come within 6 dB: it should startle.
- Single sounds are faded out after nine seconds, except those that must be heard whole
  (`SoundAsset.whole`), like twelve strokes of a clock: they step back by 10 dB after six
  seconds and go on behind the story, and a chapter that ends with them waits for the last.
- A bed or cue for which the library has nothing is named in `ChapterReport.remarks`.
- The same sound twice within 6 s is one longer swell, of ten seconds at most. Different sounds keep 3.5 s apart,
  and there are never more than six cues in a minute. Surplus cues are left out.
- The moment of a word comes from the recogniser. Without one it is estimated from the
  letters, the punctuation and the silences in the take.
- Plain style keeps the beds and leaves out all cues.

The narrator is always dry and in the middle; only characters are placed in the scene's
room. A single reader is in no room at all.

## Voices and effects

A voice is given its shape (`VoiceShaping`) by `audio/treatment.py`, which moves pitch, formants
and tempo independently by pitch-synchronous overlap-add. Up to about ±4 semitones of pitch and ±3 of formants it is hard to tell from
an untouched voice; beyond that it becomes a character voice, which may be what you want.

`apply_delivery` only does what `EngineCapabilities` says the engine cannot. Voice, delivery
and melody go through one resynthesis: a second pass costs as much naturalness as the first.
What scored badly with quality predictors is left out or kept small. A whisper is a soft
voice with breath in it; taking the voice out altogether (`audio/whisper.py`) keeps every
word but sounds like a machine. Panting, sobbing, sighing and yawning are breaths around the
line and a change of pace, not a shaking voice. Laughter and coughs are not synthesised.
However many reasons there are to slow down, a voice keeps 75 % of its own pace, unless the
line itself asks for less.

## Tuning

Settings of a book are changed with `recitara settings BOOK NAME VALUE`; see [cli.md](cli.md).

| It sounds … | Try |
|---|---|
| rushed or slow between lines | the settings `pauses.*` of the book, or the factors at the top of `pauses.py` |
| as if the background were missing | `soundscape.bed_level` 0.07 to 0.1 |
| as if cues did not come through | check that a pause follows the phrase; lower `CLEARANCE_DB` with care |
| busy | `_APART_S` and `_PER_MINUTE` in `cues.py` |
| too theatrical | the tables at the top of `audio/effects.py`, or plain style |
| choppy narration | raise `_SHORT` in `utterances.py` |
| monotonous, or restless | the setting `variation` up or down; the values at the top of `nuance.py` and `melody.py` |
| as if words were skipped | lower the engine's `max_chars` or `_COMFORTABLE` |
