# The command line

Everything the window can start can also be started here. Both work on the same projects.

```
recitara                       open the window
recitara make BOOK             from a book to audio files in one go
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
| `-b`, `--background` | start it and return at once |

## Step by step

| Command | What it does |
|---|---|
| `recitara new FILES…` | create a project; shows the chapters that were found |
| `recitara analyse PROJECT` | find out who speaks, how, and what is heard |
| `recitara cast show PROJECT` | the characters, with the source of every claim (below) |
| `recitara cast add PROJECT NAME --voice KIND` | add somebody the reading missed (below) |
| `recitara cast export PROJECT [FILE]` | write the cast to a file for the next book |
| `recitara cast import PROJECT SOURCE` | bring in a cast from a file or another project |
| `recitara words PROJECT` | names and unusual words: how they are said, heard and changed (below) |
| `recitara script show PROJECT --chapter N` | speakers, direction, scenes and sounds, with reasons; `--ids` names the lines |
| `recitara script change-sound PROJECT SOUND` | `--to "owl hooting"`, `--level 30` (per cent) |
| `recitara script remove-sound PROJECT SOUND` | take a sound out for good |
| `recitara script scene PROJECT SCENE` | `--background "forest wind"`, `--silent`, `--room cave` |
| `recitara render PROJECT` | record what is missing or out of date; `--force` records anew |
| `recitara check PROJECT` | show every line that did not simply pass its check |
| `recitara export PROJECT` | write the audio files |
| `recitara projects` | list all projects and what each one needs next |
| `recitara gutenberg search WORDS…` | search the Project Gutenberg catalogue |
| `recitara gutenberg get NUMBER` | fetch a book and create a project |

A complete book is exported or none: if chapters are missing, `export` says so. To export a
part on purpose, name the chapters with `--chapters`.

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

### Somebody the reading missed

```
$ recitara cast add canterville "Lady Agatha" --voice woman --age 71 --line c0-p5-s0
Lady Agatha is in the cast now and says this line. Next: recitara cast show canterville
```

`--voice` is `man`, `woman` or `child`. Without `--age`, and for everything else about the voice,
Recitara works out what fits. `--line` gives them a line at once. It takes the id that
`recitara script show PROJECT --chapter N --ids` prints after each line. A new analysis keeps them,
and their line.

## Speech engines and settings

| Command | What it does |
|---|---|
| `recitara engines` | every engine, whether it is ready, and if not, what to do |
| `recitara engines list --licences` | what you may do with the finished audio |
| `recitara engines install ID`, `… remove ID` | engines that live in their own environment |
| `recitara engines test ID` | say a sentence and measure the speed on this computer. Without `--out` the recording goes to a new temporary file, which is yours to delete |
| `recitara config` | show the defaults for new projects |
| `recitara config set NAME VALUE` | change one, e.g. `llm_provider ollama` |
| `recitara config key SERVICE` | store a key; `--forget` deletes it |

A key is asked for, or read from a pipe (`pass show openai | recitara config key openai`),
never given as an argument, because arguments end up in the shell's history. Keys are kept in
`config.json` in the data folder, readable only by you, and are never printed.

Keys may also come from the environment: `RECITARA_OPENAI_API_KEY` beats the stored key, which
beats `OPENAI_API_KEY`. The same goes for every service.

`RECITARA_HOME` moves all data (projects, models, settings) to another folder.

## The window

| Command | What it does |
|---|---|
| `recitara` | open the window, or bring it to the front |
| `recitara open PROJECT` | the same, at this book |
| `recitara menu-entry add` | put Recitara into the menu of your desktop (Linux); `remove` takes it out |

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
