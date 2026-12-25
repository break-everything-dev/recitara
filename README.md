# Recitara

**Turn books into full-cast audiobooks, word for word.**

*Recitara* comes from the Latin *recitare*, "to read aloud".

Give it a book, for instance one of the more than 75,000 in
[Project Gutenberg](https://www.gutenberg.org).
Recitara reads it first, works out who is in it and how they sound, gives every character a
voice of their own, puts rain on the windows when it rains, records the whole thing and then
listens to every line to make sure that nothing was dropped or changed.

![The cast of a book, with the source of every voice attribute](docs/images/cast.png)

## What it does

- **Every word, and only those.** The text is cut by code and never rewritten by a model, so
  nothing can be paraphrased, modernised or skipped. What will *not* be read, such as licence
  texts and picture captions, is listed for you.
- **A cast, not a voice.** Each character has an entry in the cast: age, pitch, pace, timbre,
  accent. Every attribute says whether it is *from the book*, with the quotation and the line,
  or *inferred*, with the reason. Disagree? Change it and listen again.
- **Voices that travel and voices that age.** Take a cast to the next book of a series, except
  the voices you do not want to reuse. Let a character grow old within one book, suddenly or
  little by little.
- **Names it has never seen.** Words that no dictionary knows are found before the recording
  starts. How they sound comes from you, from the book, from the language model or from rules,
  and is checked by ear afterwards. Nothing is spelt out letter by letter, and the few doubtful
  ones are listed for you, the most frequent first.
- **Scenes you can hear.** Ambience stays at the edge of attention, swells when the text
  mentions it and settles again. All recordings are CC0 or public domain, and you can change
  every sound beside the line that asked for it.
- **Checked against the page.** Every clip is transcribed and compared with the text. What
  does not match is recorded again; what still does not match is shown to you.
- **Your choice of reader.** Full cast or a single reader, dramatic or plain, on anything from
  an old computer to a fast graphics card or a paid service.
- **Files that work everywhere.** MP3 per chapter by default; M4B with chapter marks, M4A,
  Opus, FLAC or WAV up to 24 bit / 192 kHz if you like.
- **Out of your way.** A book takes hours. Close the window and the recording goes on, with an
  icon in the system tray that shows how far it is.
- **A window or a terminal.** A book can be made, corrected and checked from the command line from
  start to finish, and both see the same work: start in one, watch or stop in the other.

![The script: who speaks, how, and what is heard](docs/images/script.png)

## Start

You need Python 3.11 to 3.13, [ffmpeg](https://ffmpeg.org/download.html) and
[uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
git clone https://github.com/break-everything-dev/recitara.git
cd recitara
uv sync --extra recommended      # Kokoro voices, the checker, the window
uv run recitara doctor           # is everything in place?
uv run recitara                  # opens the window
uv run recitara menu-entry add   # puts it into the application menu, on Linux
```

Or in the terminal, from a Gutenberg number to finished files:

```bash
uv run recitara make gutenberg:14522               # and follow it
uv run recitara make gutenberg:14522 --background  # or let it work …
uv run recitara jobs                               # … and look in now and then
```

On a computer without a screen, `uv sync --extra kokoro --extra asr` leaves the window out.

Models are downloaded the first time they are needed (about 0.5 GB for the recommended set).
Books, models and sounds are kept in your user data folder; set `RECITARA_HOME` to keep them
anywhere else. Books you remove go to the folder `trash` in it, and take up space until you empty it
(`recitara trash empty`). The menu entry remembers the folder that is set when you add it. Keys for
paid services go to the credential store of your system.

## Which voices?

| You have | Use | |
|---|---|---|
| An ordinary computer | **Kokoro** | the default; an hour of audio takes one to two hours |
| An old computer, or no patience | **Piper** | 15 times faster than listening, a hundred speakers, plainer |
| A recent graphics card | **Qwen3-TTS** | makes a new voice for each character from its description |
| A budget | **ElevenLabs**, OpenAI, Gemini | text goes to the service; you need a key |
| Your own server | **OpenAI-compatible** | Kokoro-FastAPI, LocalAI, vLLM and the like |
| Nothing at all | **eSpeak NG**, Flite, Pico | no AI, runs on anything, sounds like it |

`uv run recitara engines` shows what is ready and how to get the rest.
[docs/engines.md](docs/engines.md) says what was tested, how fast it was and whether you may
sell the result.

## Which reader for the book?

Finding out who speaks is a job for a language model. Any of these will do:

- **Claude, GPT or another hosted model**: best results, about $0.20 to $8 per novel. The text of
  the book is sent to that company, or to whatever address you enter.
- **Ollama** or another local server: free and private; 8 billion parameters or more.
- **By hand**: Recitara shows you each question, you paste it into any chat you have and bring
  the answer back. About 2 questions per chapter, no key needed.
- **None**: rules find the speaker of about nine lines in ten in ordinary dialogue, instantly.
  Good for a first try, blind to subtleties.

More in [docs/language-models.md](docs/language-models.md).

![Listening along, with the lines that deserve attention](docs/images/listen.png)

## Recitara and the internet

Recitara collects nothing, needs no account and has no server of its own. It goes online only for
something you have started, and says beforehand what is fetched, how much, and from whom. These are
all it can contact. Each of them learns the internet address of your connection and what is asked for.

| Host | What for | When |
|---|---|---|
| `huggingface.co`, `*.hf.co` | Voices, the listening model that checks recordings, and most background sounds | A recording that needs one of them, trying out a sound or a voice, fetching them in advance, or installing an engine |
| `github.com`, `*.githubusercontent.com` | A part of the Kokoro voices. Python for the large engines, if releases.astral.sh fails | The first recording with Kokoro, fetching its voices in advance, or installing a large engine |
| `upload.wikimedia.org` | A few of the background sounds | A recording that needs one of them, trying out a sound, or fetching them in advance |
| `www.gutenberg.org` | The catalogue and the books of Project Gutenberg | Searching there, or adding a book from there |
| `pypi.org`, `files.pythonhosted.org` | Program parts of the large engines: Pocket TTS, Qwen3-TTS and Chatterbox | Installing one of them |
| `download.pytorch.org`, `download-r2.pytorch.org` | PyTorch, which the large engines are built on | Installing one of them |
| `releases.astral.sh` | Python for the large engines, if this computer does not have the version they need | Installing one of them |
| `api.anthropic.com` | Claude reads the book first. **It gets the text of the book** | With Anthropic chosen: the first reading, asking for its models, and checking whether it answers |
| `api.openai.com` | GPT reads the book first, or OpenAI speaks it. **It gets the text of the book** | With OpenAI chosen: the first reading or the recording, trying out a voice, asking for its models, and checking whether it answers |
| `api.elevenlabs.io` | ElevenLabs speaks the book. **It gets the text of the book** | With ElevenLabs chosen: casting, trying out a voice, and recording |
| `generativelanguage.googleapis.com` | Gemini speaks the book. **It gets the text of the book** | With Gemini chosen: trying out a voice, and recording |
| `ollama.com` | A model of Ollama that does not run on this computer. **It gets the text of the book** | Reading with a model whose name ends in “cloud”: Ollama passes the text on |
| An address of yours | A server of your choice reads or speaks the book. **It gets the text of the book** | The same as with a service, once you have entered its address |

Installing Recitara with `uv sync`, before it runs for the first time, takes its parts from pypi.org.

## Using Recitara offline

Once everything is here, books can be made without any connection, and just as well with Kokoro:

```bash
uv sync --extra recommended              # voices, the checker, the window
uv run recitara download                 # what is missing, how much, and from whom
uv run recitara download all             # fetch it: about 0.7 GB
uv run recitara config set offline on    # from now on, contact nobody
```

- **The first reading** stays here without a model (`--llm none`), or with one that you have fetched
  for [Ollama](docs/language-models.md). By rules alone, about nine lines in ten of ordinary dialogue
  get the right speaker; moods and sounds are found less often than by a large model.
- **Larger voices** work offline, too, after `uv run recitara engines install qwen3` or the like.
- **Books** come from your own files. Those of Project Gutenberg have to be added beforehand.
- **With nothing fetched at all**, the voices of your system read, such as eSpeak NG: every word is
  there, but it sounds like a machine, sounds are made by calculation, and nobody checks the
  recording. `recitara make` says so, and checks it once the listening model is there.

The switch is also in the settings of the window, under *Internet*. `RECITARA_OFFLINE=1` does the
same for one command.

## Good to know

- **It is not a human cast.** Kokoro reads clearly and warmly but does not act; mood comes from
  pace, pauses and signal processing. The larger engines go further.
- **English first.** Other languages can be read by engines that speak them, but speaker rules,
  number reading and the checker are tuned for English.
- **Time.** Without a graphics card, count on one to two hours for an hour of audio, checks included.
  You can stop at any time and go on later.
- **Rights.** Make audiobooks of books you may copy. Nearly all of Gutenberg's books are free of
  copyright in the United States; the few that are not say so in their header, and other countries
  have other rules. If you publish the result, read [docs/licensing.md](docs/licensing.md) first,
  switch off `output.name_source` for a book of Gutenberg's, ship the `credits.txt` that comes with
  it, and tell listeners that the voices are synthetic.

## Removing Recitara

```bash
uv run recitara uninstall    # shows what goes and what stays, and asks
```

It ends the background service and deletes voices, engines, sounds, settings, logs, your stored keys,
the menu entry and the cache of the window. **Your books stay**: texts, casts, recordings and finished
audio. `--with-books` deletes them as well. Then delete the folder you cloned. Two things may remain
that belong to uv, and that other programs may use as well:

- its cache of packages, up to several gigabytes. `uv cache clean` empties it; whatever else you use
  uv for fetches its own again.
- Python, if your computer did not have the right version. `uv python list --managed-python
  --only-installed` shows it, `uv python uninstall 3.12`, or whichever it is, removes it.

That is all; Recitara changes nothing else on your system.

If the program is gone already, delete these by hand:

| What | Where |
|---|---|
| Everything Recitara keeps; your books are in `projects`, those you threw away in `trash` | Linux: `~/.local/share/recitara`, macOS: `~/Library/Application Support/recitara`, Windows: `%LOCALAPPDATA%\recitara`, or the folder in `RECITARA_HOME` |
| Keys for paid services | entries called “Recitara” in the keyring of your desktop, the Keychain or the Credential Manager. Without such a store they are in `config.json` in the data folder |
| The menu entry, on Linux | `~/.local/share/applications/recitara.desktop` and `~/.local/share/icons/hicolor/scalable/apps/recitara.svg` |
| The cache of the window | Linux: `~/.cache/Recitara`, macOS: `~/Library/Caches/Recitara` |

A cast that you exported and a recording from `engines test` or `words --hear` lie where you put them,
or where the command said.

## Documentation

| For using it | For changing it |
|---|---|
| [Command line](docs/cli.md) | [Architecture](docs/architecture.md) and [decisions](docs/decisions/) |
| [Input formats](docs/input-formats.md) and [output formats](docs/output-formats.md) | [How a book is read](docs/analysis.md) |
| [Engines](docs/engines.md) and [language models](docs/language-models.md) | [Casting](docs/casting.md), [rendering](docs/rendering.md), [validation](docs/validation.md) |
| [Sounds](docs/sounds.md) and [pronunciation](docs/pronunciation.md) | [The window](docs/window.md) and [the service](docs/api.md) |
| [Licensing](docs/licensing.md) | [Contributing](CONTRIBUTING.md) |

## An independent project

Recitara is an independent project. It is not affiliated with, endorsed by or sponsored by Project
Gutenberg, Hugging Face, GitHub, Wikimedia, Freesound, Anthropic, OpenAI, Google, ElevenLabs, Ollama
or anybody else whose books, models, sounds or services it can use. Their names and trademarks
belong to them.

## Licence

[MIT](LICENSE). Engines, voices, models and sounds have licences of their own, see
[docs/licensing.md](docs/licensing.md).
