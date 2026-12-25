# Sounds

`create_library(config).find("rattling chains", loop=False)` turns plain words into a sound
that may be used in anything, including an audiobook that is sold. This page says where
the sounds come from, how to add one, and why the synthetic ones are built as they are.

## Three sources, in this order

1. **The user's own folder** (`SoundscapeConfig.user_folder`). Any audio file counts; its
   name is its description. See [Your own sounds](#your-own-sounds).
2. **The catalogue**: `src/recitara/soundscape/data/catalogue.json` lists real recordings.
   Only the list is in the repository. A recording is downloaded the first time a book
   needs it, checked against its SHA-256, and kept in `sounds_dir()/recordings`. *Fetch sounds*
   in the settings, `allow_sound_download`, switches that off: then nobody is contacted, and what
   is not here yet is made by synthesis. `recitara download sounds` fetches all of them at once.
3. **Synthesis**: `soundscape/synth` generates the common sounds from nothing but
   arithmetic. It needs no internet and raises no licence question.

A better source wins when the match is about as good; a much better match wins over a
better source. If a recording cannot be downloaded, the next best sound is used and the
reason is logged at *info* level. After a failed connection the library stops trying until
it is created again. If nothing fits, the answer is `None`: silence is better than a silly
sound.

## Licence policy

Only **CC0** and **public domain** recordings get in, although every one of them is still
credited: `SoundAsset` carries title, author, licence, the page that states the licence (`source_url`)
and the server the file comes from (`server`). The two differ: the page of a sound is at Freesound or
Wikimedia Commons, the file comes from a copy at huggingface.co or from upload.wikimedia.org.
`credits.txt` and the script page of the window name both. "Free to use",
CC BY, CC BY-SA and CC BY-NC are all refused, because a listener's or publisher's
obligations should never depend on which rain was playing.

The licence is checked **per file, at the place that publishes it**, by
`scripts/build_sound_catalogue.py`, never assumed from the reputation of a site:

| Host | How the licence is checked | Why this host |
|---|---|---|
| Wikimedia Commons | The Commons API: licence name must be CC0 or public domain, with no further restrictions; SHA-1 must match | Permits automated downloads |
| Freesound, by way of FSD50K | FSD50K's own metadata must say CC0 for that clip | FSD50K is a dataset by Freesound's team at UPF. It records the licence of every clip and is meant to be downloaded. We use a mirror at a fixed revision, so files and licences cannot change; its metadata is identical to the original on [Zenodo](https://zenodo.org/records/4060432) |

FSD50K: E. Fonseca, X. Favory, J. Pons, F. Font and X. Serra, *FSD50K: an Open Dataset of
Human-Labeled Sound Events*, 2020, [arXiv:2010.00475](https://arxiv.org/abs/2010.00475).
The collection as such is CC BY; each clip has its own licence, and we take only CC0 clips.

Considered and left out: **BigSoundBank** (CC0, but its `robots.txt` closes the audio files
to every automated client), **iNaturalist** (many CC0 birds, but closed to automated
clients as well; a person may pick from it by hand) and **Freesound itself** (downloads
need an account).

## Adding a recording

1. Put an entry into `catalogue.json` with the five things only a person can know:

   ```json
   {
     "id": "owl-barn",
     "title": "Barn owl",
     "kind": "event",
     "tags": ["screeching owl", "owl", "owl in a church"],
     "source": "https://commons.wikimedia.org/wiki/File:Example.ogg"
   }
   ```

2. Run `uv run python scripts/build_sound_catalogue.py`. It refuses the file if it is not
   free, and otherwise fills in `url`, `bytes`, `sha256`, `licence` and `author`. Adding
   `--contact you@example.org` tells Wikimedia how to reach you, for which they allow more
   requests per minute.
3. Listen to it, and set `start_s` and `end_s` to the useful part.

`--check` compares the whole catalogue with its sources and changes nothing.

| Field | Meaning |
|---|---|
| `kind` | `bed` runs for minutes in a loop; `event` is heard once |
| `tags` | Ordinary words. **The first tag names everything that can be heard**; the others are further ways to ask for it. A tag matches only if all of it is asked for, so `creaking door` does not answer "the door slammed". Never name something that is not in the recording |
| `repeats_every_s` | An event that also makes sense as a bed, in which it recurs at about this interval: an owl, but not a door slamming |
| `on_the_beat` | A bed cut to a whole number of beats, to be looped exactly: a clock |
| `low_cut_hz` | Removes everything below it. The default of 40 Hz takes out rumble; raise it where traffic can be heard under a bird |
| `high_cut_hz` | Dulls everything above it: the same children under a blanket, the same cannon miles away |
| `strokes` | Clocks and bells: how often it strikes in the recording. It then only answers to that hour |
| `stroke_every_s` | A clean single stroke that may be repeated at this interval, up to twelve times |
| `notes` | What a colleague should know, such as why it was trimmed |

Good recordings are longer than 12 s if they are beds, free of speech, music and traffic,
and not clipped. A bed must not have one feature that stands out: twelve seconds of wind
with a whistle in it become a whistle every few seconds, which sounds like a bird. If a word is missing from the library's vocabulary, add it to the right
group in `soundscape/vocabulary.py`; every sound profits.

## Your own sounds

Point the library at a folder. `Old church bell.wav` answers to "church bell". For more
control, put a file with the same name and the ending `.json` next to it. Everything in it
is optional:

```json
{"title": "Lake at the cottage", "tags": ["lapping water"], "licence": "CC BY 4.0",
 "author": "B. Jones", "source": "https://example.org/lake", "loop": true}
```

Without `loop`, files of twelve seconds or more are treated as beds. What you may do with
your own files is between you and their authors; the credits will repeat what you wrote.

## From words to a sound

`matching.py` reduces description and tags to concepts, so "the clank of chains" and
"rattling chains" are the same. Each concept has a weight: things that sound by themselves
count most, then objects and actions, then materials, places and moods; shades such as
"soft" or "old" only decide between candidates. A sound needs to cover 42 % of the
description. Beds may be layered: "rain and wind" becomes two sounds if no single one has
both. A request for something special may be met with something more general, a nightingale
with birds, but only if there is nothing better.

Voices, music and silence are known words with no sound behind them, so they count against
a match. Voices belong to the cast. What nobody in particular utters without words is a
sound like any other: a ghost's groan, somebody snoring next door, children giggling.

**Clocks strike as often as they should.** Listeners count. When a description names the
hour ("striking midnight", "tolling three", "the half hour"), `strokes.py` works out the
number and a single stroke is repeated that often, each ringing on under the next: every
2.3 s for a tower bell, 1.3 s for a house clock. Without a number there are three. Twelve
strokes of a tower bell take half a minute, so such an asset has `whole` set: it only makes
sense when heard to its end, and a mixer should not fade it out early.

`tests/unit/soundscape/test_coverage.py` holds the wishes of a real production, all wordings
that reading by rules can produce, and some 120 staples of old novels, each with what may
answer. `uv run pytest -s` on it prints what is not met. Add a line when a book asks for
something new.

An event cut from a bed is a seven-second swell ("a gust of wind"). Moods never become
events. The seed only decides between equally good sounds and between variations of
synthetic ones, and always decides the same way.

## What every sound has in common

`prepare.py` brings everything to 48 kHz stereo and then:

- removes rumble below 40 Hz;
- **normalises loudness to −23 LUFS** (`REFERENCE_LUFS`), measured after ITU-R BS.1770-4 on
  both channels together. Beds are measured as a whole with the standard's gating, events
  at their loudest moment. That moment is 3 s long, or as long as the sound itself if that
  is shorter (at least 0.4 s); otherwise a knock would be made far too loud to make up for
  the silence after it. A mixer that knows the loudness of the voice can therefore apply
  "5 %" as a plain gain to any asset;
- turns down moments in a bed that go more than 3 dB beyond its own usual peaks, so nobody
  jumps, while a clock keeps its tick;
- keeps peaks below −1 dBFS;
- spreads mono recordings gently over two channels in a way that cancels exactly when
  played in mono.

Beds loop without a seam. Short recordings are cut into overlapping pieces and strung
together in shuffled order to about 40 s, because a bird that calls every fifteen seconds
on the dot gives a loop away sooner than any click. The crossfade measures how alike the
two ends are and corrects its curves, so steady tones do not swell and noise does not dip.

Prepared sounds are kept as FLAC in `sounds_dir()/prepared`. Raise `PREPARATION` in
`shelf.py` when you change how sounds are made, or old files will be used again.

## Synthesis

| Module | Sounds |
|---|---|
| `weather` | wind, howling wind, rustling leaves, light and heavy rain, rain on a window, distant and close thunder |
| `water` | waves, stream, dripping cave |
| `fire_and_night` | crackling fire, crickets |
| `places` | room tone, hall tone, draught in old walls, murmuring company, ship's timbers |
| `objects` | clock ticking and striking, church bell, heartbeat, knock, footsteps |
| `metal` | rattling chains, a suit of armour falling |
| `friction` | creaking door, creaking boards, scrubbing, rustling cloth |
| `horns` | hunting horns far away |
| `moods` | eerie, tense, dreamy, melancholy, magical, "strange music" |

Three ideas do most of the work:

- **Time is a circle.** Noise comes from random spectra, control curves are periodic, and
  events that run past the end carry on at the beginning. There is no seam to hide.
- **Everything varies, at every time scale.** Filtered noise sounds like filtered noise
  because it is constant. `drift` moves loudness and pitch over seconds and fractions of
  seconds at once; `texture` moves neighbouring bands independently.
- **Model the cause, not the spectrum.** Rain is drops, a stream is bubbles, a fire is
  splits that set off more splits, a creak is a surface that sticks and slips, thunder is
  a kilometre of crooked channel arriving piece by piece.

### Why "eerie" sounds the way it does

Descriptions such as "an eerie old house at night" name no sound at all, so the bed has to
suggest one without telling the listener what to feel. It rests on what makes people
uneasy: signs of something that cannot be placed.

- **Low tones that beat slowly.** Pairs a fraction of a hertz apart swell and sink every
  few seconds. Left and right get different pairs, so the sound has no direction. A minor
  second and a tritone above the root never settle into a chord.
- **Breathy whistles** that almost become a note and then do not, like air under a door.
- **Creaks, far away and irregular**, about one in eleven seconds, off to one side and deep
  in reverberation: evidence of someone, never close enough to be sure.
- **No melody, no pulse.** A tune would turn the scene into a film trailer, and a regular
  beat is something one gets used to.

*Tense* swaps the space for pressure: a tight low cluster and a thin high edge. *Dreamy*
uses open fifths in a slow haze, *melancholy* a low minor colour under a tired wind,
*magical* sparse high glints over a faint glow.

### Music that is not music

The library has no music, but books are full of "strange, ethereal music" and of horns
behind the hills. Both are answered with a colour rather than a tune: one slow swell of the
*dreamy* bed, and a call on the natural harmonics that are all a horn without valves can
play.

### How the sounds were judged

Recordings were chosen by their human labels in FSD50K (nothing with speech, music or
traffic where it does not belong), by level, noise floor, clipping and rumble, and by
looking at their spectrograms.

Synthetic sounds were compared with recordings of the same thing: level per octave,
strength of loudness changes from one every two seconds to 64 per second in three bands,
and peakiness. Spectrograms were checked for clicks at the loop point, for steady lines
that do not belong, and for identical channels. Finally an audio tagger trained on
AudioSet was asked what it heard. It is no perfect judge (it takes a real creaking chair
for a zipper), but it is an impartial one:

- recognised for what they are: light rain, rain on a window, stream, crickets, knock,
  bells, clock, distant thunder, hunting horns;
- plausible by measurement, but not recognised: waves, wind, footsteps, close thunder,
  ship's timbers, creaking wood. Except for the ship there are good recordings of all of
  these in the catalogue, and the synthetic version only plays offline.

- doubtful: the falling armour (struck metal, but closer to a cowbell than to a crash; a
  recording of falling iron comes first), rustling cloth, scrubbing and the draught, for
  which there are no recordings.

Both checks were needed: the labels gave away a voice behind a bee and a motorcycle behind
the rain, the tagger found people talking in a farmyard and behind giggling children. All
were taken out.

Nobody has listened to every sound with their own ears yet. If one bothers you, it is
probably wrong: trim it, replace it, or change its generator.
