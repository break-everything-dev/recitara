# Licensing

Recitara's own code is [MIT](../LICENSE). What you make with it also depends on four other
things. This page is a map, not legal advice.

## 1. The book

Make audiobooks only of texts you are allowed to copy and perform. Nearly all books in Project
Gutenberg are free of copyright in the United States. A few thousand are not: their authors only
allowed Gutenberg to share them, and the header of such a book says what you may do. Outside the
United States the rule is often "70 years after the author's death", so check your country, and
check translators and illustrators too.

"Project Gutenberg" is a trademark. Recitara leaves Gutenberg's header and licence out of the
reading and lists them under *what will not be read*. If you give the audiobook away or sell it,
do not use the Gutenberg name for it unless you follow
[their licence](https://www.gutenberg.org/policy/license.html). So that you know where a text came
from, its web address is in `credits.txt`, in `audiobook.json` and in the tags of the audio. Before
you pass a book on, switch that off and write the files again; it takes seconds and records nothing:

    recitara settings BOOK output.name_source off
    recitara export BOOK

Recitara fetches single books that you ask for. It is not made for bulk downloads; for those,
Gutenberg asks people to use [its mirrors](https://www.gutenberg.org/policy/robot_access.html).

## 2. The voices

Every engine states its licence in `recitara engines` and in [engines.md](engines.md), including
whether finished audio may be sold. In short:

| Voices | Pass on or sell the audio? | What you have to say |
|---|---|---|
| Kokoro, Qwen3-TTS, eSpeak NG, Flite, Pico | yes | nothing |
| Piper, Pocket TTS, Chatterbox | yes | who made the recordings behind the voices; `credits.txt` does |
| Piper, large American cast | think first: training began with a voice made of recordings for research only | the same |
| OpenAI | yes | that the voices are made by AI; `credits.txt` does |
| ElevenLabs | only on a paid plan | nothing on a paid plan. On the free one, “elevenlabs.io” in the title: add it yourself |
| Gemini, a server of your own | their terms decide | their terms decide |
| The voices of macOS | **no**: [Apple's licence](https://www.apple.com/legal/sla/), under "Voices", allows personal, non-commercial use only | |
| The voices of Windows | Microsoft's terms do not say that you may, so better not | |

`credits.txt` lies next to the finished audio and names the voices as well as the sounds, in words
that can be passed on as they are. Some services require you to tell listeners that a voice is
synthetic. We think you should do so in any case.

Recitara has no function for copying the voice of a person of your choice. Engines that work from
a reference recording use voices they designed themselves or corpora released for this purpose.

## 3. The sounds

Only CC0 and public-domain recordings are used, plus sounds that Recitara computes itself. They
may be used for anything. `credits.txt` in the output folder names them all the same. If you add
your own folder of sounds, their terms are up to you. See [sounds.md](sounds.md).

## 4. Software you install next to it

| Part | Licence | How it is used |
|---|---|---|
| ffmpeg | LGPL or GPL, depending on the build | a separate program |
| Kokoro's pronunciation stage | GPL-3.0 | comes with the optional extra `kokoro` |
| eSpeak NG as a voice | GPL-3.0 | a separate program |
| Piper | GPL-3.0 | an optional extra |
| faster-whisper, the Whisper models | MIT | an optional extra |
| Qt for Python (PySide6), only its LGPL modules | LGPL-3.0 | the optional extra `desktop`, for the window |
| jeepney | MIT | comes with the extra `desktop` on Linux |
| Besley, Cabin, Literata | OFL-1.1 | fonts of the window, part of Recitara |
| Lucide | ISC | icons of the window, part of Recitara |

Recitara contains the CMU Pronouncing Dictionary (BSD-style licence), rearranged. The `cmudict`
package on PyPI, which is GPL-3.0, is not used.

The tables of voices and sounds use facts from the VCTK, LibriSpeech, LibriTTS-R and FSD50K
datasets, which are under CC BY 4.0. [NOTICE](../NOTICE) gives the credit; keep that file if you pass Recitara on.

The GPL parts are not included in Recitara and are not needed to run it. If you *distribute* a
bundle that contains them, the GPL applies to that bundle. It never applies to your audiobook.

## Who is behind it

Recitara is an independent project. It is not affiliated with, endorsed by or sponsored by Project
Gutenberg, Hugging Face, GitHub, Wikimedia, Freesound, Anthropic, OpenAI, Google, ElevenLabs, Ollama
or anybody else whose books, models, sounds or services it can use. Their names and trademarks
belong to them.
