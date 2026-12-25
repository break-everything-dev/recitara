# The command line

What the window can do can be done here as well, and both work on the same projects.

| Only in the window | Instead, here |
|---|---|
| playing the finished audiobook, with the text beside it and the place where you stopped | the files in the project's `output` folder, for any player |
| hearing a voice, a line, a word or a sound at once | `cast hear`, `script hear`, `words --hear` and `script try-sound` write it to a file |
| leafing through the script as through a book, with a colour for each voice | `script show` |
| how the window looks and what closing it means | nothing: it is about the window |

And only here, because they are for scripts and for looking after an installation: `--json`, `-b`,
exit codes, `service run`, `uninstall`, a recording of a single line or word as a file, and another folder for
the questions of a reading by hand (`llm_base_url`).

```
recitara                       open the window
recitara make BOOK             from a book to audio files in one go
recitara projects              your books, and what each one needs next
recitara doctor                check that everything needed is in place
```

`recitara open PROJECT` opens the window at one book. The window needs Qt for Python and a
display; without them everything below works all the same.

Results go to standard output, progress and notes to standard error, so output can be piped.
`--json` prints a result for programs. `recitara COMMAND --help` lists all options.

## In one go

```bash
recitara make emma.epub
recitara make gutenberg:14522 --llm ollama:qwen3:8b --format mp3,m4b
recitara make chapters/ --engine kokoro --cast single --style plain --no-sounds
recitara make sequel.epub --cast-from first-book.cast.zip --chapters 1-3 --out ~/Audiobooks
```

`BOOK` is a file, several chapter files, a folder, or `gutenberg:NUMBER` (the address of the
book's page works too). Several files are read in the order people count: `ch2` before `ch10`.

**Run the same command again** after an interruption, or with other options. The project of
the first run is found by the content of the files, and only what is missing or no longer fits
is done. The name of the project will do as well: `recitara make emma`. Options you leave out
keep the value they had. Naming another model than last time has the book read again; what you
decided in the meantime stays.

| Option | Meaning |
|---|---|
| `--engine ID` | speech engine, see `recitara engines` |
| `--cast full\|single` | a voice for everyone, or one reader |
| `--style dramatic\|plain` | acted, or read calmly |
| `--sounds` / `--no-sounds` | ambience and sound effects |
| `--llm PROVIDER:MODEL` | language model that reads the book; `none` uses rules only |
| `--chapters 1-3,7` | only these; everything else in the book stays untouched |
| `--cast-from FILE\|PROJECT` | take over the voices of an earlier book |
| `--format mp3,m4b` | any of mp3, m4b, m4a, opus, flac, wav |
| `--out DIR` | write the files there instead of the project's `output` folder |
| `--chapter-pattern REGEX` | how chapter headings look, if they are not found |
| `--footnotes`, `--captions` | read footnotes, or the captions of pictures, aloud as well |
| `--set NAME=VALUE` | any other setting of the book, such as `pauses.sentence=0.8`; may be repeated |
| `-y`, `--yes` | download what is missing without asking (below) |
| `--force` | record everything from scratch, even what is up to date |
| `-b`, `--background` | start it and return at once |

`--chapter-pattern`, `--footnotes` and `--captions` belong to how the file is read, once, when the book
is added. With other values the same file becomes another project.

**What has to be downloaded is said first**: voices, the listening model that checks the recording,
background sounds, each with its size and the host it comes from. In a terminal you are asked once,
and "no" ends with what to do instead. A script is not asked. Once everything is on your computer,
nothing is said and nothing is contacted. `analyse` and `render` do the same.

If the listening model cannot be had, for want of a connection or because Recitara is to stay
offline, the book is recorded all the same, and its lines count as unchecked. The same command makes
up for it later: it fetches the model and listens, and only lines that fail are spoken anew. Without
voices nothing is begun.

## Step by step

| Command | What it does |
|---|---|
| `recitara new FILES…` | create a project; shows the chapters that were found |
| `recitara settings PROJECT` | every choice about the book, what it does, and changing it (below) |
| `recitara analyse PROJECT` | find out who speaks, how, and what is heard |
| `recitara book PROJECT` | title, author, files and what is done; `recitara book edit` corrects them (below) |
| `recitara chapters PROJECT` | the chapters and how far each one is; rename them or leave them out (below) |
| `recitara cast show PROJECT` | the characters, with the source of every claim, and correcting them (below) |
| `recitara cast add PROJECT NAME --voice KIND` | add somebody the reading missed (below) |
| `recitara cast export PROJECT [FILE]` | write the cast to a file for the next book |
| `recitara cast import PROJECT SOURCE` | bring in a cast from a file or another project |
| `recitara words PROJECT` | names and unusual words: how they are said, heard and changed (below) |
| `recitara script show PROJECT --chapter N` | speakers, direction, scenes and sounds, with reasons, and correcting them (below); `--ids` names the lines |
| `recitara render PROJECT` | record what is missing or out of date; `--force` records anew |
| `recitara check PROJECT` | show every line that did not simply pass its check, accept it or record it again (below) |
| `recitara export PROJECT` | write the audio files |
| `recitara projects` | list all projects and what each one needs next |
| `recitara remove PROJECT` | move a book to the trash (below) |
| `recitara gutenberg search WORDS…` | search the catalogue of Project Gutenberg, which is fetched from www.gutenberg.org once a week (6 MB). Asks before the first time unless `--yes` is given |
| `recitara gutenberg get NUMBER` | fetch a book and create a project |

A complete book is exported or none: if chapters are missing, `export` says so. To export a
part on purpose, name the chapters with `--chapters`.

`recitara book emma`, `chapters emma`, `cast emma` and `script emma` are short for `… show emma`.
What you correct counts as decided by you: a new analysis does not touch it. If a correction puts
something out of date, you are told what, and which command makes it right.

### The book and its chapters

| Command | What it does |
|---|---|
| `recitara book show PROJECT` | what is known about the book, where its files are, what is still to do |
| `recitara book edit PROJECT --title TITLE` | also `--author`, `--translator`, `--year`, `--series`, `--number`: what is written into the finished files; `""` empties a field |
| `recitara book edit PROJECT --cover FILE` | set the cover, a JPEG or PNG picture |
| `recitara chapters show PROJECT` | the chapters, their length, and what each one still needs |
| `recitara chapters rename PROJECT N TITLE` | another name in the player and for the file; the heading that is read stays |
| `recitara chapters leave-out PROJECT 1-3,7` | leave chapters out of the audiobook; nothing is deleted |
| `recitara chapters put-back PROJECT 2` | take them in again |
| `recitara chapters unread PROJECT` | the passages that are not read, and why; `--reason footnote`, `--all` in full |

### The settings of a book

```
$ recitara settings emma soundscape
Name                       Value           What it does
soundscape.enabled         on              Background sounds and effects, such as rain or a …
                                           Takes on or off.
soundscape.bed_level       0.1             How loud the sound behind a whole scene is, …
                           default: 0.05   Takes 0 to 1, or 0% to 100%.
…
$ recitara settings emma pauses.sentence 0.8
pauses.sentence is 0.8 now. It was 0.6.
12 chapters have to be put together again, which takes seconds; nothing is spoken anew.
Next: recitara make emma
```

After a change you are told which chapters no longer fit. Nothing is recorded before you ask for it.

| Command | What it does |
|---|---|
| `recitara settings PROJECT` | all of them, with what they do; a value that differs from the default is marked |
| `recitara settings PROJECT NAME` | one, or a group such as `pauses` |
| `recitara settings PROJECT NAME VALUE` | change one |
| `recitara settings PROJECT --set NAME=VALUE` | the same; repeat it to change several at once |
| `recitara settings PROJECT --reset NAME` | back to the default; also for a group. The language is that of the book and has none |

`make`, `new`, `render` and `export` take `--set NAME=VALUE`, too.

| Name | What it does | Takes |
|---|---|---|
| `cast_mode` | Who reads. With full_cast every character has a voice of their own, like a radio play; with single_reader the narrator reads everything. | full_cast or single_reader |
| `reading_style` | How they read. dramatic: they whisper, shout and tremble where the book says so. plain: calm and even throughout. | dramatic or plain |
| `engine` | The speech engine the voices come from. auto takes the best one that is ready and can read the language. | auto, or the id of an engine such as kokoro |
| `language` | The language the book is written in. It decides which speech engines can read it, and how the words sound. | a language or its code, such as German, de or en-GB |
| `seed` | The number that chance begins with. The same number gives the same reading again; another one varies each line in another way. | a whole number from 0 to 4294967295 |
| `variation` | How much pitch, speed, loudness and pauses vary from line to line, as they do when people read. More is livelier, then restless; 0 leaves every line as the engine says it. | a number from 0 to 1.5 |
| `soundscape.enabled` | Background sounds and effects, such as rain or a closing door. Off leaves only the voices. | on or off |
| `soundscape.bed_level` | How loud the sound behind a whole scene is, compared with the voice. Low values stay at the edge of attention, 0 is silence. | 0 to 1, or 0% to 100% |
| `soundscape.cue_level` | How loud a sound gets at the words that mention it, compared with the voice. | 0 to 1, or 0% to 100% |
| `soundscape.room_acoustics` | Characters sound as if they were in the room of their scene: a church echoes, a bedroom does not. The narrator never does. | on or off |
| `pauses.sentence` | Silence between two sentences. More makes the reading calmer, less makes it hurry. Commas and “she said” get a part of it. | a number from 0 to 5 seconds |
| `pauses.paragraph` | Silence between two paragraphs. | a number from 0 to 5 seconds |
| `pauses.speaker_change` | Silence before somebody else answers in a conversation. Quick exchanges get less. | a number from 0 to 5 seconds |
| `pauses.scene_break` | Silence where the book leaves a gap or prints `* * *` between two scenes. | a number from 0 to 10 seconds |
| `pauses.after_heading` | Silence after the title of a chapter has been read. | a number from 0 to 10 seconds |
| `pauses.chapter_end` | Silence after the last word of a chapter, before the next one begins. | a number from 0 to 10 seconds |
| `validation.enabled` | Every recorded line is listened to and compared with the text, and recorded again if it does not match. Off is quicker, but nobody notices a wrong or missing word. | on or off |
| `validation.recogniser` | Which speech recognition model listens. auto takes the one that finds mistakes best; others can be slower or overlook more. | auto, none, or the name of a Whisper model such as small.en; that of a repository on huggingface.co or a folder works, too, but nobody has verified those |
| `validation.min_match` | How much of a line has to be understood for it to count as right. Higher finds more slips of the tongue, and doubts more lines that are fine. | 0 to 1, or 0% to 100% |
| `validation.max_retries` | How often a line that failed is recorded again before it is shown to you. | a whole number from 0 to 10 times |
| `output.formats` | Which kinds of audio file are written. mp3 plays everywhere, m4b is one file with chapter marks, opus is the smallest, flac and wav lose nothing. | one or more of mp3, m4b, m4a, opus, flac, wav, with commas between them |
| `output.one_file_per_chapter` | One file for each chapter; off writes the whole book into one. M4B is always one file with chapter marks. | on or off |
| `output.name_source` | The web address that the text came from goes into the files and into credits.txt. Switch it off before you pass on a book of Project Gutenberg: their name may only go along under their terms. | on or off |
| `output.sample_rate` | Resolution of the sound in time. 44100 is that of a CD, and more is hardly ever heard. Only FLAC and WAV keep more than 48000. | a whole number from 16000 to 192000 Hz |
| `output.bit_depth` | Resolution of the loudness in FLAC and WAV files. 16 is that of a CD; 24 is for people who go on working with the sound. | 16 or 24 bit |
| `output.bitrate_kbps` | Quality of MP3, M4B, M4A and Opus files, and their size. 64 is small, 128 good, 320 the best. | a whole number from 32 to 320 kbit/s |
| `output.loudness_lufs` | How loud the finished chapters are as a whole. -19 is usual for audiobooks; -16 is louder, like most podcasts. | a number from -31 to -9 LUFS |
| `output.peak_dbtp` | How loud the loudest moment may be. Closer to 0, some players crackle. | a number from -9 to 0 dBTP |

Two of them are worth knowing when something does not work. Without the recognition model, which is
downloaded for the first check, `validation.enabled off` makes the book without comparing it with
the text. And a file that names no language, or the wrong one, is put right with
`recitara settings PROJECT language German`; if the chosen engine cannot read it, you are told which
ones can.

### Removing a book

```
$ recitara remove emma
“Emma” is in the trash now: /…/recitara/trash/emma-20260131-184500
Put it back: recitara trash restore emma
It still takes 1.4 GB. To free them, delete it for good: recitara trash empty emma
```

| Command | What it does |
|---|---|
| `recitara trash` | the books in the trash, when they were removed, and the space they take |
| `recitara trash restore BOOK` | put one back; if its name is taken by now, it gets the next free one |
| `recitara trash empty` | delete all of them for good, after asking; `--yes` does not ask |
| `recitara trash empty BOOK` | delete only this one |

This is Recitara's own trash and not that of the system: the folder `trash` next to `projects` in the
data folder. **Space becomes free only when you empty it.** Nothing in it is ever deleted by itself,
and it holds the text and the recordings of a book as before. Files that you saved elsewhere with
`--out` are not touched. A book that is being recorded cannot be removed; stop the job first.

### Names and unusual words

```
$ recitara words dracula
Word        Said                        Times  First place
Helsing     HEL-sing      inferred        322  I have written to my old friend and master, …
Skinsky     SKIN-skee     inferred         12  This he was to give in charge to a certain …
depite      dih-SPYT?     inferred          2  Arsk for the depite.
```

What would be heard wrong most often comes first: doubtful words, and frequent ones. So the first
few lines are the ones worth hearing. A question mark means that nobody is sure. `by the voice`
means that a word looks regular and the voice reads it by itself. Under *Said* is then what Kokoro,
Piper, eSpeak NG or Flite will make of it. Other voices cannot tell, and it is what we expect.

| Option | Meaning |
|---|---|
| `--hear WORD` | write how the narrator says it, in its first sentence, to `--out FILE` (`WORD.wav`) |
| `--hear WORD --alone` | the word without its sentence |
| `--hear WORD --as HOW` | try something without keeping it |
| `--set WORD=HOW` | say it like this from now on; may be given several times |
| `--forget WORD` | drop what you had set |
| `--all`, `--json` | every word; as data for programs |

`HOW` is a word in syllables with the stressed one in capitals (`her-MY-uh-nee`), phonetic script
between slashes (`/hərˈmaɪəni/`), or any spelling that sounds right. Afterwards
`recitara render PROJECT` records only the lines that have the word.

### Reviewing a cast

```
$ recitara cast show canterville --character virginia
Virginia E. Otis  virginia, main, 41 lines
  Voice: Emma 70 % + Isabella 30 %
  What    Value   How we know  Where or why
  gender  female  documented   “a little girl of fifteen” (canterville.txt:212)
  age     15      documented   “a little girl of fifteen” (canterville.txt:212)
  pitch   0.3     inferred     young and lively
```

*documented* means the quotation was found in the book, at that line. *inferred* gives a
reason you can disagree with. *yours* is what you decided; a new analysis does not touch it.
Values that nobody chose are not listed.

### Correcting a cast

Characters are named by their id, their name or one of their other names, in small or capital
letters.

| Command | What it does |
|---|---|
| `recitara cast hear PROJECT WHO` | write their voice to `WHO.wav`, or to `--out FILE`; `--text`, `--manner whisper` |
| `recitara cast voice PROJECT WHO --age 70` | also `--gender`, `--pitch`, `--pace`, `--energy`, `--timbre warm,dark`, `--accent`, `--description`; a voice that fits is found at once |
| `recitara cast recast PROJECT WHO` | another voice for the same description |
| `recitara cast lock PROJECT WHO`, `… unlock …` | keep a voice whatever happens, or not any longer |
| `recitara cast reuse PROJECT WHO --no` | give them a new voice in the next book of the series; `--yes` keeps it |
| `recitara cast rename PROJECT WHO --name NAME` | also `--also OTHER_NAME` and `--part main`: a larger part chooses its voice first |
| `recitara cast merge PROJECT WHO SAME_AS` | two entries are the same person; the second one stays and says all the lines |
| `recitara cast teller PROJECT WHO` | who tells the story, in books that say “I”; `narrator` gives it a voice of its own |

```
$ recitara cast voice canterville "mrs umney" --age 80 --timbre creaky,thin
Voice of Mrs. Umney: Lily 80 % + Alice 20 %. A new voice was chosen to fit the description.
Listen to it: recitara cast hear canterville mrs-umney
2 chapters have to be recorded again. Next: recitara render canterville
```

A voice can change in the course of the book, because somebody grows up or falls ill. `cast show`
numbers these stretches.

| Command | What it does |
|---|---|
| `recitara cast add-stretch PROJECT WHO --chapter 5` | from there on it can sound different; `--line ID` begins at a line, `--name`, `--glide` gets there little by little |
| `recitara cast voice PROJECT WHO --stretch 1 --age 60` | how it sounds there; `hear` takes `--stretch`, too |
| `recitara cast change-stretch PROJECT WHO 1` | `--chapter`, `--line`, `--name`, `--glide` or `--no-glide` |
| `recitara cast remove-stretch PROJECT WHO 1` | go on as before it |

### Somebody the reading missed

```
$ recitara cast add canterville "Lady Agatha" --voice woman --age 71 --line c0-p5-s0
Lady Agatha is in the cast now and says this line. Next: recitara cast show canterville
```

`--voice` is `man`, `woman` or `child`. Without `--age`, and for everything else about the voice,
Recitara works out what fits. `--line` gives them a line at once. It takes the id that
`recitara script show PROJECT --chapter N --ids` prints after each line. A new analysis keeps them,
and their line.

### Correcting a script

Lines are named by the ids that `script show --ids` and `check` print, such as `c0-p5-s0`.

| Command | What it does |
|---|---|
| `recitara script show PROJECT --doubtful` | the lines of the whole book whose speaker is little more than a guess |
| `recitara script confirm PROJECT LINE…` | they are with the right speaker |
| `recitara script speaker PROJECT LINE WHO` | somebody else says it; for somebody new: `cast add --line` |
| `recitara script direct PROJECT LINE --mood sad` | also `--strength 80`, `--loudness whisper`, `--pace 0.9`, `--state sighing`, `--note "to herself"`; `--plain` takes everything back |
| `recitara script hear PROJECT LINE` | write the line as it will sound to `LINE.wav`, or to `--out FILE` |
| `recitara script add-sound PROJECT LINE SOUND` | a sound at this line; `--at "door creaked"` names the words, `--level 30` how loud it is in per cent of the voice |
| `recitara script change-sound PROJECT SOUND_ID` | `--to "owl hooting"`, `--level 30` |
| `recitara script remove-sound PROJECT SOUND_ID` | take a sound out for good |
| `recitara script scene PROJECT SCENE` | `--background "forest wind"` replaces all of them; `--silent`, `--room cave`, `--setting "an attic"` |
| `recitara script add-background PROJECT SCENE SOUND` | one more background; `… remove-background …` takes one away |
| `recitara script try-sound WORDS` | write the sound that these words lead to into a file, and say whose it is; `--throughout` for a background |

### Settling what the check found

```
$ recitara check canterville --chapters 1
1. I  9 min, 76 ok, 1 doubtful, 1 failed, 0 unchecked
Line           At  Result   Speaker          Text                  What is wrong
c0-p3-s2-u0  1:12  failed   mr-otis          "I will take the …    “ghost” is missing
c0-p9-s1-u0  4:05  warning  washington-otis  "What a horrid …      “stein” instead of “stain”
```

| Command | What it does |
|---|---|
| `recitara script hear PROJECT LINE` | listen to it |
| `recitara check accept PROJECT LINE…` | it is fine, whatever the check says; `--undo` takes that back |
| `recitara check retake PROJECT LINE…` | record these lines again, and nothing that is up to date |

How strict the check is, how often a line is tried again and whether anything is checked at all are
settings of the book (`validation.*`, above).

## Speech engines and settings

| Command | What it does |
|---|---|
| `recitara engines` | every engine, whether it is ready, and if not, what to do |
| `recitara engines list --licences` | what you may do with the finished audio |
| `recitara licences` | everything this installation of Recitara is made of; `recitara licences NAME` prints one licence |
| `recitara engines install ID`, `… remove ID` | engines that live in their own environment. Says first how much is downloaded and from whom, and asks in a terminal unless `--yes` is given |
| `recitara engines test ID` | say a sentence and measure the speed on this computer. Without `--out` the recording goes to a new temporary file, which is yours to delete |
| `recitara download` | what can be fetched from the internet in advance, how much it is, from whom, and what of it is here |
| `recitara download NAME…` | fetch it: `voices` (of the engine for new books), any engine, `listening`, `sounds`, `catalogue`, or `all` |
| `recitara config` | show the defaults for new projects and what each one does (below) |
| `recitara config set NAME VALUE` | change one, e.g. `llm_provider ollama` |
| `recitara config key SERVICE` | store a key; `--forget` deletes it |

A key is asked for, or read from a pipe (`pass show openai | recitara config key openai`),
never given as an argument, because arguments end up in the shell's history. It is never printed.

Keys are kept by the credential store of your system: the keyring of the desktop on Linux (KWallet,
GNOME Keyring or another that offers the Secret Service), the Keychain on macOS, the Credential
Manager on Windows. The data folder holds only their names. On a computer without such a store, for
instance a server, Recitara stores nothing until you agree with `--in-file` to `config.json`, which
only you can read. `RECITARA_KEY_STORE=off` keeps Recitara away from the store altogether.

### Defaults

New books start with these. Those you have already keep what they have.

| Name | What it does | Takes |
|---|---|---|
| `engine` | The speech engine new books start with. auto takes the best one that is ready and can read the language. | auto, or an id from `recitara engines` |
| `llm_provider` | Who finds out which character says what: a language model on this computer or a service, or nobody. none goes by simple rules. | none, ollama, anthropic, openai, openai-compatible or relay |
| `llm_model` | Which model of that provider reads the book. | a name such as qwen3.5:9b, or nothing for the usual one |
| `llm_base_url` | Where the language model is, if not at its usual address. openai-compatible needs it; for relay it is the folder the questions are written to. | an address such as http://localhost:1234/v1, or nothing for the usual one |
| `llm_context_tokens` | How much text the language model can take in at once, in tokens of about four letters. Set it to what your own server was started with; more means fewer questions. | a whole number from 1024 upwards, or nothing |
| `speech_base_url` | Where your own speech server is. Only the engine openai-compatible uses it. | an address such as http://localhost:8880/v1, or nothing |
| `speech_model` | Which model your own speech server uses for new voices. Only the engine openai-compatible uses it. | a name the server knows, or nothing for tts-1 |
| `allow_sound_download` | Whether recordings of background sounds are fetched from the internet (huggingface.co, upload.wikimedia.org) when a book needs them. Off, Recitara makes its own sounds. | on or off |
| `sound_folder` | A folder with sounds of your own. It is searched first; name the files after what they are, such as “church bells.wav”. | the path of a folder, or nothing |
| `offline` | Whether Recitara stays off the internet altogether. On, it uses only what is on this computer, and what would need more says so instead of trying. The environment variable RECITARA_OFFLINE does the same and beats this. | on or off |

With `offline` on, a language model or a speech server that runs on this computer can still be used.
`RECITARA_OFFLINE=1 recitara make BOOK` does without the internet once, `RECITARA_OFFLINE=0` allows
it once.

### Environment variables

Those with `API_KEY`, `BASE_URL` or `MODEL` in their name may begin with `RECITARA_`, like
`RECITARA_OPENAI_API_KEY`. Then they are meant for Recitara only and beat what is stored; without
it, what is stored beats them.

| Name | What it is for |
|---|---|
| `RECITARA_HOME` | the folder for all data: projects, models, settings |
| `RECITARA_OFFLINE` | `1` keeps Recitara off the internet, `0` allows it; both beat the setting `offline` |
| `RECITARA_KEY_STORE` | `off` keeps Recitara away from the credential store of the system |
| `ANTHROPIC_API_KEY` | key for reading books with Claude |
| `OPENAI_API_KEY` | key for OpenAI, for reading books and for voices |
| `ELEVENLABS_API_KEY` | key for the voices of ElevenLabs |
| `GEMINI_API_KEY` | key for the voices of Google |
| `GOOGLE_API_KEY` | the same, if there is no `GEMINI_API_KEY` |
| `OPENAI_COMPATIBLE_API_KEY` | key for a server of your own, if it asks for one |
| `OPENAI_COMPATIBLE_BASE_URL` | address of your own speech server; `speech_base_url` does the same |
| `OPENAI_COMPATIBLE_MODEL` | model of your own speech server; `speech_model` does the same |

The rest belongs to the desktop. Recitara goes by what it finds there, and you will hardly ever set
one yourself.

| Name | What it is for |
|---|---|
| `DISPLAY` | with one of these three there is a screen, and the window can open (Linux) |
| `WAYLAND_DISPLAY` | the same |
| `QT_QPA_PLATFORM` | the same; it tells Qt how to draw |
| `QT_QPA_PLATFORMTHEME` | which dialogs for files Qt uses; without it those of your desktop |
| `QV4_GC_TIMELIMIT` | how Qt tidies up its memory; without it in one go |
| `XDG_CURRENT_DESKTOP` | whether KDE Plasma is asked if the session is ending |
| `XDG_DATA_DIRS` | where to look for the file dialogs of the desktop |
| `XDG_DATA_HOME` | where the menu entry is written |
| `XDG_ACTIVATION_TOKEN` | lets a window that is open already come to the front |
| `DESKTOP_STARTUP_ID` | the same on older desktops |

## The window

| Command | What it does |
|---|---|
| `recitara` | open the window, or bring it to the front |
| `recitara open PROJECT` | the same, at this book |
| `recitara menu-entry add` | put Recitara into the menu of your desktop (Linux); `remove` takes it out |
| `recitara uninstall` | delete everything Recitara keeps on this computer except your books, after showing it: voices, engines, settings, stored keys, menu entry. `--with-books` takes the books as well |

The window comes with the extra `desktop`, which is part of `recommended`. What is started here
shows there, and the other way round: both are clients of the same service.

## In the background

`make`, `analyse`, `render`, `export` and `engines install` are done by a background service,
one per data folder. It starts by itself when it is needed, and ends five minutes after the
last job if nobody is there. The window uses the same one, so window and terminal always see
the same jobs. They run one after the other, except that finished files are written at once, even
while another book is being recorded.

A command shows the progress and waits for the result. **Ctrl+C stops the job.** Closing the
terminal does not: the job goes on. With `-b` the command returns at once.

```
$ recitara make emma.epub -b
Started making “emma” in the background.
See how far it is:  recitara jobs watch 3f9a2c11d0e4
Stop it:            recitara jobs stop 3f9a2c11d0e4
```

| Command | What it does |
|---|---|
| `recitara jobs` | what is running, waiting and recently finished, with the time left; `--all` for more |
| `recitara jobs watch [ID]` | follow a job, whoever started it; Ctrl+C ends only the watching |
| `recitara jobs stop [ID]` | stop a job; finished work is kept |
| `recitara service` | say whether the service runs and whether it has anything to do |
| `recitara service stop` | end it; with `--now` even if it is at work |
| `recitara service run` | run it in this terminal until Ctrl+C, for a server or for looking at it |

The beginning of an id is enough, and with only one job none is needed. The service uses the
keys that are in the environment of the command that started a job, for that job only. It runs
until you log out; what was running then is marked as interrupted, and the same command goes on.
Its log is `logs/recitara.log` in the data folder.

## Exit status

| Status | Meaning |
|---|---|
| 0 | done |
| 1 | not possible; the reason is one line on standard error |
| 2 | wrong usage |
| 3 | done, but some lines did not pass their check; see `recitara check` |
| 70 | a bug in Recitara; the message says where to find the details |
| 130 | stopped with Ctrl+C; run the command again to go on |
