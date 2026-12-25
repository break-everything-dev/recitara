# Speech engines

Recitara does not synthesise speech itself. It drives engines of three families: classic
ones without AI, neural ones on your computer, and services you pay for. `recitara engines`
lists them, `recitara engines install <id>` sets one up.

## Which one should I use?

| Your situation | Engine | Why |
|---|---|---|
| An ordinary computer | `kokoro` | The default. Warm, accurate, and a large cast by blending |
| An old or weak computer, or a quick draft | `piper` | 15 times faster than listening, a hundred speakers |
| A recent graphics card | `qwen3` | Makes a voice to measure from each character's description |
| The most expressive reading, and you will pay for it | `elevenlabs` | Whispers, sobs and laughs on direction. Recommended by reputation: we could not try it |
| Something else you already run | `openai-compatible` | Any server with OpenAI's speech API |
| Nothing else works | `espeak` | Speaks on everything, sounds like it |

`auto` takes the first available of `kokoro`, `piper`, `pocket`, `flite` and `espeak` that reads the
language of the book, and the voices of the `system` if there is nothing else, because audio made
with those is not to be passed on. It never chooses an engine that costs money or
crawls without a graphics card. Kokoro and Piper count as available as soon as their package is
installed: the first recording downloads their voices (354 MB for Kokoro). Before that they cannot
be heard, and the window offers to fetch them. To record at once without them, choose another
engine by its name.

**Other languages than English:** the free choices are `qwen3` (German, French, Spanish,
Italian, Portuguese, Russian, Japanese, Korean, Chinese) and `espeak` (34 languages, all of
them spoken by a robot). The remote engines read most. Everything else reads English only and
says so instead of reading German with an English accent. Single Greek and Russian words in
an English book are respelt by sound (`tts/letters.py`).

**Names and invented words:** `kokoro`, `piper`, `espeak`, `flite`, `pico` and `elevenlabs` (version
4) can be told how a word sounds. The others get it respelt, which works less often. What that
means in numbers is in [pronunciation.md](pronunciation.md#how-well-it-works).

## All engines

*Speed* is computing time divided by playing time on two processor cores: 0.5 means
an hour of audio takes half an hour. *Tested* means that we produced speech with it and a
speech recogniser understood it; the others follow the documentation of their makers and
are checked against mock servers only. We had no graphics card to measure with, so memory
needs of `qwen3` and `chatterbox` are estimates.

| Engine | Licence, and may you sell the audio? | Needs | Speed | Strengths and limits | Tested |
|---|---|---|---|---|---|
| **Local, neural** | | | | | |
| `kokoro` Kokoro 82M | Voices Apache-2.0, pronunciation GPL-3.0. Yes | 0.4 GB disk, 0.8 GB memory | 0.6 | Warm and accurate. No acting: mood comes from pace and signal processing | yes |
| `piper` Piper | GPL-3.0, voices CC BY 4.0, CC0 and public domain. Yes, with the credit in `credits.txt` | 0.3 GB disk, 0.4 GB memory | 0.07 | Large cast, very fast. Flatter: its pitch moves half as much as Kokoro's | yes |
| `piper-libritts` Piper, large American cast | GPL-3.0, voices CC BY 4.0. Think first: training of the American voices began with one made of recordings for research only | 0.2 GB disk, 0.4 GB memory | 0.07 | The same with 140 more Americans. Never chosen by itself | yes |
| `qwen3` Qwen3-TTS 0.6B and 1.7B | Apache-2.0. Yes | a graphics card is advised, large download | 7 without a graphics card | Invents a voice from a description and keeps to it | yes, on a CPU only |
| `pocket` Pocket TTS | MIT, model CC BY 4.0. Yes, with the credit in `credits.txt` | 1.3 GB disk | 0.5 | Natural and a little spontaneous. 19 voices, one speed | yes |
| `chatterbox` Chatterbox Turbo | MIT, reference voices CC BY 4.0. Yes, with the credit in `credits.txt` | 4 GB graphics memory, 5 GB disk | 10 without a graphics card | Really laughs, sighs, gasps and whispers, but does not shout. Abandoned by its makers, watermarked | yes, on a CPU only |
| **Remote** | | | | | |
| `elevenlabs` ElevenLabs v4 | Commercial. Yes on paid plans, no on the free one | key | network | Voices that act on direction, and thousands of them | no |
| `gemini` Gemini 3.8 Flash TTS | Commercial. Google claims no rights; check its terms | key | network | 30 voices that take direction | no |
| `openai` gpt-audio-1.5 | Commercial. Yes, and listeners must be told that it is AI | key | network | 10 voices that take direction | no |
| `openai-compatible` | Depends on the server | an address | depends | Doorway to anything else | no |
| **Classic** | | | | | |
| `system` macOS and Windows voices | The system's terms. For your own ears only: Apple forbids passing the audio on, and Microsoft does not say that you may | nothing | not measured | Nothing to install | no |
| `pico` SVOX Pico | Apache-2.0. Yes | 5 MB, Linux | 0.01 | One pleasant woman: for a single reader | yes |
| `flite` Flite | BSD-style. Yes | 15 MB | 0.02 | Two men and a woman, recorded long ago | yes |
| `espeak` eSpeak NG | GPL-3.0 program. Yes | 5 MB | 0.005 | A voice for everyone, all of them robots | yes |

Things to know before you choose:

- **OpenAI** retires its speech models (`tts-1`, `tts-1-hd`, `gpt-4o-mini-tts`) on
  6 January 2027. The `openai` engine therefore uses `gpt-audio-1.5`, a conversational model
  that is told to read. It returns a transcript, and any take that strays from the text is
  rejected. Until that date the old models can be reached through `openai-compatible` with
  the address `https://api.openai.com/v1`.
- **Compatible servers**: a voice remembers its server and model, because the same name
  sounds different elsewhere. Another model (`speech_model` among the
  [defaults](cli.md#defaults)) applies to voices cast from then on; after another address,
  characters have to be cast again.
- **ElevenLabs** gets stage directions in square brackets only if the model acts on them
  (v3 and v4). Older models would read them aloud.
- **Chatterbox** was retired by its makers in August 2026 and marks everything it says with
  an inaudible watermark.
- **Pocket TTS** can copy voices, but its makers give those weights only to people who sign
  in and accept terms, so Recitara offers the ready-made voices. Two of them, *cosette* and
  *jean*, come from recordings that forbid commercial use and are left out.
- **Piper** and the pronunciation stage of **Kokoro** are GPL-3.0. That is why both are
  extras you install yourself (decision 3). It concerns the software, not your audiobook.

## How the larger engines are installed

`qwen3`, `pocket` and `chatterbox` get an environment of their own, `engines/<id>` in the data folder,
because their packages would quarrel with ours. What is installed there is written down in Recitara:
every package, with its version and its digest, as it was when we tested the engine. The installer
refuses anything else. The weights come from fixed revisions, too.

On an NVIDIA card, Recitara asks the driver which generation the card is and takes the newest build
of PyTorch that knows both. A card that no build knows, or a driver that is too old, means the
processor does the work. Chatterbox needs an old PyTorch that does not know the cards of 2025 and
later.

The installer keeps its cache inside that folder and deletes it when it is done, so `recitara engines
remove` leaves nothing behind.

## How a character gets a voice

Every engine that comes with ready-made voices describes them on `VoiceCard`s. Casting
(`tts/matching.py`) scores each card against the character's `VoiceDesign`: gender first,
then accent, age, pitch, timbre and quality, with a penalty for sounding like someone who
is already in the cast. What the best voice still lacks is written into `VoiceShaping`
(`tts/residual.py`) and done by signal processing afterwards. This is kept small, because a
voice that has been moved far sounds processed: formants move by 1.5 semitones at most and
roughness ends at 0.2, the limits up to which a listening model saw no loss of quality.

- **Kokoro** voices are vectors, so two can be mixed: `{"blend": {"bm_george": 0.7,
  "bm_lewis": 0.3}, "speed": 0.95}`. Mixes stay within one accent and one gender. It is the
  only engine whose voices can change gradually over the years; the others, which declare no
  `voice_blending`, switch from one voice to the next. For
  eight characters of a test cast, a speaker-recognition model rated two lines of one
  character 0.84 alike on average, and lines of different characters 0.68 at most and
  mostly below 0.3. The most alike share a base voice: there are only four British men to
  mix.
  Left alone, Kokoro sings every sentence to nearly the same tune. Each line therefore takes
  60 % of its melody, not of its sound, from another good voice of the same gender. Lines of
  up to 60 characters are spoken between their neighbours and cut out by the times the
  network gives for each phoneme: of 36 single words, a recogniser understood 31 when they
  were spoken alone and all 36 in context.
- **Children** up to 13 are played by women, boys too, as in animation films. Pitch and
  size of the voice are then moved towards published averages for that age.
- **Old people** get the oldest voice there is, plus some unsteadiness and, unless the
  pace was set, a slightly slower tempo.
- **Qwen3-TTS** works differently. One model invents a voice from the description and
  records a few seconds of it, once. Another speaks every line in the voice of that
  recording, which is stored in `models/voices` and travels with an exported cast.

The numbers on the cards of Kokoro, Piper and Pocket are measured, not guessed:
`scripts/measure_voices.py` lets every voice read the same passage and notes pitch, pace,
brightness, clarity and intelligibility; `scripts/build_voice_tables.py` adds what the
corpora say about their speakers and keeps those that pass. `piper` offers 111 voices: 108 of VCTK
and three American men with a model each, because VCTK has few. `piper-libritts` offers the same
108 and the best 140 of a spread sample of 235 from LibriTTS-R. Ages are
known for VCTK only, whose speakers are 18 to 38. All others are guesses and tagged
`age guessed` on the card, so an elderly character may get a voice that merely sounds rough
and slow.

## Adding an engine

Write `src/recitara/tts/acme.py`, add the class to `_ENGINES` in `tts/registry.py`, done. Set
`automatic=True` in its `EngineInfo` only if `auto` may choose it.
An engine with ready-made voices needs this much:

```python
"""Acme: what makes it special, in one line."""

_CARDS = (
    VoiceCard(id="ann", name="Ann", gender=Gender.FEMALE, age=30, accent="en-GB", pitch_hz=205),
    VoiceCard(id="bob", name="Bob", gender=Gender.MALE, age=50, accent="en-GB", pitch_hz=105),
)


class AcmeEngine(CastFromCards):
    """Runs the ``acme`` program."""

    info = EngineInfo(
        id="acme",
        name="Acme",
        tier=EngineTier.CLASSIC,
        summary="One sentence that helps somebody choose.",
        licence="MIT. Finished audio may be sold.",
        capabilities=EngineCapabilities(pace=True, max_chars=500),
        recommended_for="Whom it is for.",
    )

    def status(self) -> EngineStatus:
        return program_status("acme", package="acme", elsewhere="Get it from https://acme.example")

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        return _CARDS if language.startswith("en") else ()

    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        return EngineVoice(
            engine="acme",
            params={"voice": match.card.id, "speed": design.pace.value},
            shaping=shaping_for(design, match.card),
            label=match.card.name,
        )

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        params = request.voice.params
        speed = number(params, "speed", 1.0) * request.delivery.pace
        return speak_to_file(
            "Acme",
            text,
            lambda script, sound: [
                "acme",
                "-v",
                str(params["voice"]),
                "-s",
                str(speed),
                "-i",
                str(script),
                "-o",
                str(sound),
            ],
        )
```

The base class splits long text, trims silence, keeps callers in line and casts. Rules:

- Declare in `capabilities` only what the engine truly does. The renderer imitates the rest,
  and would otherwise do nothing or do it twice.
- `params` must be enough to get the same voice again, on another computer too.
- `status()` is quick, never raises, and `fix` is something the user can do. Commands come
  from `recitara.extras`, which knows how Recitara was installed.
- Whatever takes memory is let go in `_release()`. `close()` calls it, possibly from another
  thread while a line is being spoken; that is how a cancelled job stops an engine.
- An engine that can be told the sounds of a word says `phonemes=True` and returns its notation
  from `_phonemes(ipa, request)`; `pronunciation/notations.py` has several. Without that, words the
  voice cannot know arrive respelt, "her-my-uh-nee". An engine that takes directions sets
  `sounds_in_direction` and mentions them there. See [pronunciation.md](pronunciation.md).
- An engine with a stage of its own for phonemes tells in `foretell(words)` how it will read words
  that nobody helps it with. That is shown to people, and keeps it from naming letters.
- `_known_voice` checks the voice against `voices()`. Casts can come from strangers.
- `tested=True` is for engines whose speech was heard and understood, not for passing tests.
- Whatever asks another computer calls `internet.allow` first; `fetch` and `web.send` do. Add the host
  to `internet.HOSTS`, or a test fails.
- Anything that needs PyTorch derives from `IsolatedEngine` and brings a script in
  `tts/worker/guests/` that defines `download()` and `speak(...)`. It runs in an
  environment of its own (decision 2) and must not import Recitara. `download()` has to bring
  everything: while the engine speaks, its process cannot reach the internet.
- Remote engines use `web.send`, which retries, and `credentials.credential`, so that keys
  come from the settings or the environment and never appear in a message.
