# Changelog

What changed for people who use Recitara. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), the versions
[Semantic Versioning](https://semver.org/). The reasons behind a change are in the message of
the merge that brought it (`git log --first-parent`), those behind a design in
[docs/decisions](docs/decisions/).

## [Unreleased]

The first version.

### Reading a book

- Text files, folders of chapters, EPUB, HTML, Markdown, Word and PDF, and any book of Project
  Gutenberg by its number. Chapters are found by themselves or with a pattern of yours.
- A language model finds the characters, who says each line and how, the scenes and the sounds:
  a hosted one, one on your own computer, any chat by hand, or none at all, with rules only. It
  labels the text and can never change it.
- Everything it says is marked as *from the book*, with the place, or *inferred*, with the reason.

### Voices

- A voice for each character, or one reader; acted or read calmly. Voices can change in the
  course of a book, and a cast can be taken to the next book of a series.
- Somebody the reading missed can be added, right at the line they say.
- Speech engines for every computer: Kokoro, Piper, eSpeak NG, Flite, Pico, the voices of the
  system, Pocket TTS, Qwen3-TTS, Chatterbox, and as services OpenAI, compatible servers,
  ElevenLabs and Gemini. Each says what you may do with the audio. Voices that are for your own
  ears only are never chosen for you while there are others, and Piper's large American cast has
  to be asked for by name, because of how it was trained.
- `credits.txt`, next to the finished files, names whoever has to be named for the voices and the
  sounds, in words you can pass on as they are. The web address of the text can be left out.
- Names and unusual words are found, looked up or worked out, said the same way throughout the
  book and the series, checked by ear, and listed for you to correct. A word is read letter by
  letter only where the book means letters.

### Keys

- Keys for paid services are kept by the credential store of the system: KWallet, GNOME Keyring and
  the like on Linux, the Keychain on macOS, the Credential Manager on Windows. Without one, a key
  goes into a file that only you can read, and only if you agree. Keys in environment variables are
  never written down.

### Sound

- Ambience and effects from 170 free recordings and from synthesis, quiet under the voice and
  louder where the text mentions them.
- Every line is transcribed and compared with the page; what differs is recorded again.
- MP3, M4B with chapter marks, M4A, Opus, FLAC and WAV.

### Privacy

- Recitara can be told to stay offline, with `recitara config set offline on` or the variable
  `RECITARA_OFFLINE`. What would need the internet then says so instead of trying. Models and servers
  on your own computer can still be used.
- Before a book is read or recorded, `make`, `analyse` and `render` say what has to be downloaded, how
  much it is and from whom. In a terminal they ask once; `--yes` answers beforehand.
- `recitara download` lists what can be fetched in advance and fetches it: voices, the listening
  model, background sounds, the catalogue of Project Gutenberg. A server that asks for a pause gets
  it, and one that refuses does not keep the rest away.
- A recording fetches what it lacks before the book is read, and not in the middle. Without the
  listening model it is made all the same; the next run checks it.
- The window says the same above the button that makes the audiobook. Its settings have a page
  *Internet*: a switch to stay offline, everything that can be fetched in advance, and a list of
  everybody Recitara can contact, with what for and when.
- Where a language model or a speaking service on the internet can be chosen, it says that the text
  of the book is sent there, and to whom. No company is contacted because a page is open: a button
  asks for its list of models.
- Searching Project Gutenberg happens on your computer, in their catalogue. Nothing is fetched while
  you type, and the window says beforehand what the first search downloads.
- A book of Project Gutenberg that is under copyright says so when it is added.
- Where a sound comes from is told completely: the page that states its licence, and the server that
  the file was downloaded from.
- Chatterbox brings along the recordings of everybody it can imitate when it is installed.
- The libraries behind the voices report nothing to their makers. ONNX Runtime, on which Kokoro and
  Piper run, would do so unless told not to.

### Working with it

- A window for Linux, Windows and macOS, and a command line that can do the same work, except for
  playing the finished audiobook.
- Every choice about a book has a name and a description, and can be changed at any time: the
  length of pauses, how much the voices vary, how strictly the recording is checked, or not at all,
  the loudness of the finished files, the language of a book whose file names none or the wrong one.
  In the window they are under *More settings* where the recording is made; `recitara settings` shows
  them, and `--set NAME=VALUE` changes them on the way. You are told which chapters have to be made
  again, and in the window one click takes the change back.
- The first chapter can be made alone, to hear how the book will sound before hours are spent on it.
  So can any others (`--chapters 1-3,7`, or *Choose chapters* in the window), and the whole book can
  be recorded again from the beginning (`--force`, or *Record it all again*).
- A removed book can be put back from the trash, and the trash can be emptied, for one book or for
  all: in the library of the window, or with `recitara remove` and `recitara trash`. You see how
  much space it takes.
- The command line corrects what the window corrects: title, author and cover of a book, names of
  chapters and which are left out, names and parts of characters, two entries that are the same
  person, who tells the story, how somebody sounds and where in the book that changes; who says a
  line and how, the sounds around it, and what to do about a line that failed its check. Voices,
  lines and sounds can be heard before anything is recorded. Footnotes and captions can be read, too.
- `recitara config` says what each default does and what it takes. The model of your own speech
  server is one of them (`speech_model`).
- Recording goes on in the background when the window is closed, and both the window and the
  command line can follow and stop it. In the settings of the window, *Work* lists what is being done
  for any book and what is over, with the reason if something stopped, and can end the background
  service while the window stays.
- *Check-up* in the settings of the window shows what `recitara doctor` shows: whether ffmpeg, voices
  and the models are there, how much space the disk has, which books cannot be read. A language model
  on the internet is asked whether it answers only when you press the button for it.
- A speech engine can be tried with words of your own: you hear it, see how quick it is on this
  computer, and may keep the recording. The window also asks for the context size of a language model
  on a server of your own, and for the model of your own speech server.

[Unreleased]: https://github.com/break-everything-dev/recitara/commits/main
