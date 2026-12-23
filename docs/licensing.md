# Licensing

Recitara's own code is [MIT](../LICENSE). What you make with it also depends on four other
things. This page is a map, not legal advice.

## 1. The book

Make audiobooks only of texts you are allowed to copy and perform. Books in Project Gutenberg
are not protected by copyright in the United States. Elsewhere the rule is often "70 years after
the author's death", so check your country, and check translators and illustrators too.

"Project Gutenberg" is a trademark. Recitara leaves Gutenberg's header and licence out of the
reading and lists them under *what will not be read*. If you give the audiobook away or sell it,
do not use the Gutenberg name for it unless you follow
[their licence](https://www.gutenberg.org/policy/license.html).

Recitara fetches single books that you ask for. It is not made for bulk downloads; for those,
Gutenberg asks people to use [its mirrors](https://www.gutenberg.org/policy/robot_access.html).

## 2. The voices

Every engine states its licence in `recitara engines` and in [engines.md](engines.md), including
whether finished audio may be sold. In short: Kokoro, Qwen3-TTS, Pocket TTS (with credit) and
Chatterbox allow it, ElevenLabs only on paid plans, and Piper's American voice deserves a closer
look first. Some services require you to tell listeners that a voice is synthetic. We think you
should do so in any case.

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

The tables of voices and sounds use facts from the VCTK, LibriTTS and FSD50K datasets, which are
under CC BY 4.0. [NOTICE](../NOTICE) gives the credit; keep that file if you pass Recitara on.

The GPL parts are not included in Recitara and are not needed to run it. If you *distribute* a
bundle that contains them, the GPL applies to that bundle. It never applies to your audiobook.
