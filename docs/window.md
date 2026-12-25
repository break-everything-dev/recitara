# The window

A Qt application in `src/recitara/desktop`. It does no work itself: everything about books comes
from the background service through `recitara.client`. Decision
[4](decisions/0004-qt-window-and-service.md) says why.

```bash
uv sync --extra recommended            # with Qt
uv run recitara                        # or `recitara-window`; `recitara open emma` opens a book
uv run recitara menu-entry add         # into the menu of the desktop, on Linux
```

## What only one of the two can do

Window and command line are equal clients of the service, and what one can do the other should be
able to do as well. These are the exceptions, and there should be a reason for each new one.

| Only in the window | Why |
|---|---|
| playing the finished audiobook with the text, and hearing voices, lines and sounds at once | a terminal has no player; there, the same is written to a file |
| appearance, size of the letters, motion, tray, and what closing the window means | they are about the window |

| Only on the command line | Why |
|---|---|
| results for programs (`--json`), exit codes, starting something and returning at once (`-b`) | for scripts |
| `recitara service run` | runs the service in the foreground, on a server or to look at it |
| `recitara uninstall` | a program cannot well remove itself while it runs |
| a single line, word or sound as a file (`script hear`, `words --hear`, `script try-sound`) | the window plays them |
| another folder for the questions of a reading by hand (`config set llm_base_url`) | for programs that answer them |

## Where things are

| Place | Holds | May use |
|---|---|---|
| `model/` | the rules and the wording of the window, as plain functions | `domain`, `contract` |
| `bridge/` | one `QObject` for each page, and what they share | `model`, `client` |
| `press/` | sets a chapter as the page of a book, and paints it | `model` |
| `qml/Recitara/Ui/controls` | buttons, fields, dialogs, covers | `Theme`, `Icons` |
| `qml/Recitara/Ui/parts` | what several pages show: engines, language models, work going on | controls, a bridge handed to them |
| `qml/Recitara/Ui/pages`, `shell` | the pages, what they are made of in a folder each, and what surrounds them | controls, parts, one bridge each |
| `app.py`, `main.py` | puts it together, starts it | everything |
| `portal.py`, `media_panel.py` | file dialogs, media keys and media panel of the desktop | `bridge` |
| `window.py`, `tray.py`, `notifications.py`, `single.py`, `session.py` | closing, tray, coming back, logging out | `model`, `bridge` |

What the command line needs as well is in `recitara.contract`: `wording/` says what things are called,
`editing/` what a person can change about a cast.

If you want to change a sentence or a rule, look in `model/` and there first. **QML decides nothing about
books**: no wording, no sorting, no sums. The window's process stays light: no numpy, no parser,
no web framework, and even `httpx` is only loaded by the worker that connects.
`tests/unit/test_light_clients.py` and the import contract keep watch.

## Look at it

```bash
uv run python -m recitara.desktop.gallery                 # every control in every state
uv run python scripts/shots.py library --dark             # a picture of a page, without a screen
uv run python scripts/shots.py script --size 960x640 --scale 1.5 --state recording
uv run python tests/desktop/sample_service.py /tmp/shelf  # the real service with a sample shelf
RECITARA_HOME=/tmp/shelf uv run recitara-window           # … and the window on it
```

Without a driver, Qt paints a `Shape` even where it has been scrolled out of view. So whatever is
drawn with lines and curves is a `Drawing` or an `Icon`, never a `Shape`: it is a picture there.

A page that nobody has looked at is not done: 1440×900 and 960×640, light and dark, 100 % and
150 %. Qt draws the pictures itself when there is no screen. `--driver` under `xvfb-run` shows
what a graphics driver makes of it.

`uv run python scripts/qml.py --fix` formats the QML and lists new files in `qmldir`; without
`--fix` it checks, as `scripts/check.sh` and CI do. The check knows the types of the bridges, so
a misspelt property is found there.

## Building a page

Every page has a file for its bridge and one for its QML, and both are wired up already. Fill
them in. **The library is the example**: `bridge/library.py` and `pages/LibraryPage.qml`.
A page that grows is taken apart into a folder of its name, such as `pages/make/`; what several
pages use is in `parts/`, and what knows nothing of books in `controls/`.

### The bridge

```python
@QmlElement
@QmlUncreatable("The frame of the book makes it.")
class CastBridge(Bridge):
    changed = Signal()  # every bridge declares its own

    def __init__(self, hub, book, parent=None):
        super().__init__(hub, parent)
        self.book = book
        self._needs(book.project, book.cast)  # the page is `ready` once these are there

    @Property(str, notify=changed)
    def heading(self) -> str:
        return count(len(self.book.cast.value.characters), "voice")
```

- **`hub`** has one of each for the whole window: `link` (asks the service), `jobs`, `notices`,
  `navigation`, `loudspeaker`, `audiobook`, `services`, `preferences`.
- **`book`** (`OpenBook`) has a `Document` for everything the service knows about the book:
  `project`, `chapters`, `cast`, `omissions`, `words`, `output`, and by chapter
  `chapter(n)`, `script(n)`, `report(n)`, `timeline(n)`. It reads one when somebody first wants
  it and again whenever the book changes, whoever changed it. `book.job` is the latest job.
- **`_needs(…)`** names what the page cannot do without, `_likes(…)` what it can show later,
  `_drop(…)` what it no longer shows. `changed` is emitted whenever one of them changes.
- **Lists** that change while somebody looks are `Rows`; `show()` touches only what differs, so
  focus and scrolling survive. For short lists that rarely change a `QVariantList` will do.
- Import `Property` and `QmlUncreatable` from `bridge/qt.py`: the same thing, with types. Import
  `recitara.client` for types only, under `TYPE_CHECKING`.

Two ways to do something:

```python
# Start something, or fetch something once. `busy` names it until the answer is there.
self._start("record", lambda client: client.render(self.book.id))
self._do("folder", lambda client: client.project(self.book.id).output_folder, self._show)

# Change a document: it shows at once, goes out in order, and is taken back if refused.
self.book.cast.change(
    lambda client, version: client.replace_character(self.book.id, changed, based_on=version),
    expect=lambda cast: cast.replace(changed),  # how it will probably look
    settle=lambda cast, answer: cast.replace(answer),  # what the service made of it
    refused=self.hub.notices.problem,
    part=lambda cast: cast.get(changed.id),  # has a version of its own
)
```

If somebody else was faster, the change is refused, the latest version shows, and the user is
told. For scripts the recipes for `expect` and `settle` are in `model/script_changes.py`.

**Never wait in the window's thread.** Everything that asks the service goes through
`hub.link.ask` or something built on it.

**Never use a signal of a base class as `notify`**: Qt for Python 6.12 crashes. And give every
`QObject` a parent or end it with `deleteLater()`; `collecting.py` explains what would happen.

### The QML

```qml
pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Bridge
import Recitara.Ui

FocusScope {
    id: page

    required property CastBridge bridge
    required property Navigation navigation

    Loaded {                       // the page, "Fetching the cast…", or why it cannot be fetched
        anchors.fill: parent
        of: page.bridge
        what: "the cast"

        Scroll { … }
    }
}
```

- Colours, fonts, gaps and durations come from `Theme`, never from a number of your own.
- Controls ask, pages answer: `Switch { on: bridge.rain; onToggled: on => bridge.setRain(on) }`.
  A control shows what the page says, so a refused change jumps back by itself.
- What somebody types is theirs until they are done. Put `FieldValue { into: name; value: … }` into
  a `TextField` or `TextArea` that shows something of the service, and answer `settled`. A `Binding`
  would write over half a word whenever anything on the page changes. Somebody
  who leaves the page, or the program, is done, too: the window then sends `settled` for them.
- `Scroll` for whatever scrolls; for a `ListView` set `interactive: false` and put a `Wheel` in
  it. `LongList` for rows of different heights that may be hundreds: it makes only those near the
  view, and nothing jumps when a row turns out higher than was thought. `ListRow` for rows, `ContextMenu` for the right mouse button, `ConfirmDialog` before what
  is hard to take back, `Problem` for what went wrong, `Empty` for a page with nothing on it.
- `asynchronous` on a `Loader` changes nothing here: Qt makes the content at once all the same. What
  takes too long has to be made in portions, as `LongList` does it, or not at all.
- Name each key once in a `Shortcut`. `StandardKey.Close` next to `"Ctrl+W"` is the same key
  twice on some desktops, and Qt then does nothing.
- Pages about a book have the spine to their left: 248 pixels wide, 204 below a width of 1100.

### The text of a chapter

`Prose` shows a chapter with its voices, sounds and marks; decision
[5](decisions/0005-printed-pages.md) says how. The bridge of the page makes a `ProseText`:

```python
self._text = ProseText(hub.appearance, self)
self._text.show(chapter, script, assign_colours(cast.characters), describe)  # after any change
self._text.hear(TextRange(120, 180))  # these words are being spoken; None for silence
```

```qml
Scroll {
    id: scroll

    Prose {
        id: prose
        width: 560
        text: page.bridge.text
        viewTop: scroll.contentY - y          // measured from the top of the text
        viewHeight: scroll.height
        onPressed: (line, offset) => …        // the mouse, or a screen reader
        onReached: line => text.mark(line)    // the arrows; bring it into view, too
        onActed: line => …                    // Enter
        onNudged: by => scroll.contentY += by // words are being marked beyond the edge
    }
}
```

- Offsets are always places in `Chapter.text`. `text.placeOf(offset)` has the `y` and `height` of
  the line of print there, measured from the top of the text; `scroll.goTo()` glides to a place.
- `mark(line)` makes a line the current one: it gets a frame and the keyboard. With `keepsFrame:
  false` the frame shows only while the keyboard is in the text.
- Marking words with the mouse, Ctrl+C and Esc work by themselves. Copies have the words as they
  are in the file.

Files and folders are chosen with `FileDialog` and `FolderDialog` from `QtQuick.Dialogs`. On Linux
Qt for Python would draw them itself; `portal.py` has it use those of the desktop. What may take a
while with files, such as looking into a folder, runs in a worker: `hub.link.ask` serves for that,
too.

### The trash

A book that is let go moves to the folder `trash` in the data folder. The message that says so has
*Take it back* on it, and *Trash, 2 books* above the shelf leads to all of them (`bridge/trash.py`):
each can be put back or deleted for good, and only that frees space. Its size is worked out by
looking at every file, so it is asked for when somebody looks, and not whenever a book changes.

### Sound

`hub.loudspeaker` plays one `Track` at a time: a file, or sound that has to be made first.
`PlayButton` shows what it does. Underneath, `bridge/player.py` is the only place that knows Qt's
own player. Voices keep their pitch at every speed. Without a sound device a recording goes on in
silence, so that the text can still be followed, and the user is told; when a device appears, the
sound goes there.

Chapters are played through `hub.audiobook`. It goes on to the next chapter whatever page is
open, asks for the newest recording, and remembers in `listening.json` where somebody stopped in
each book. On Linux `media_panel.py` shows the chapter in the panel of the desktop and answers
media keys (MPRIS), also while the window is hidden.

The text follows the voice clip by clip (`model/following.py`): the report of the check knows
when each of them begins, which is finer than the lines of the script.

### Parts that several pages share

| Part | Its bridge | How a page makes it |
|---|---|---|
| `EnginePicker` | `EngineChoice` | `EngineChoice(hub, value, choose, language=…, parent=self)` |
| `ModelPicker` | `ModelChoice` | `ModelChoice(hub, value, choose, self)` |
| `JobStatus` | none | hand it the words from `model/job_progress.py` |
| `OwnServer` | none | the address of a server of the user's own |
| `TryEngineDialog` | `EngineTrial` | the list of engines has one: `EngineChoice.trial` |
| `ChaptersDialog` | `ChapterChoice` | `ChapterChoice(hub, book, read, make, self)`; without `make` it only reads |

```python
self._engine = EngineChoice(
    hub,
    lambda: self._settings.engine,  # what is chosen: an id, or "auto"
    self._set_engine,  # called with another one
    language=lambda: self._language,  # engines that cannot read it are not offered
    parent=self,
)
...


def _update(self) -> None:
    self._engine.renew()  # whenever the choice may have changed
    super()._update()
```

`EnginePicker { bridge: page.bridge.engine; navigation: page.navigation }` then does everything
else: installing with progress, what is missing, and the way to the keys in the settings.
Installing goes on whichever page is open. What the engines, the language models and the user's
defaults are is in `hub.services`, a `Document` for each.

`navigation.openSettings("keys")` opens a group of the settings, and
`navigation.openTextAt(chapter, start)` the script where a quotation stands: `detail` is then
`place_in_text(start)`, which `offset_of` reads.

**Nobody is contacted because a page is open.** What goes over the internet begins with a click, and
the page says beforehand what is fetched, how much, and from whom. `hub.services.downloads` has what
can be fetched in advance, `book.coming` what the next step for a book fetches; `model/internet.py`
turns both into words, and `InternetBridge` is the page *Internet* of the settings. A language model
is asked for its list only if it is on this computer, or by a button (`ModelChoice.askForModels`).

A change that is sent as a whole, such as a character, must be built when its turn comes, on
`document.known`: what the change in front of it has led to would otherwise be taken back.

### Work in the background

`WorkBridge` shows every job the service remembers, for any book: what runs or waits, and what is over,
with its result or its error. It also ends the service. That is no trap: the window says so, and
the next thing it asks for starts the service again.

### Is everything in place?

`project/checkup.py` looks at everything Recitara needs, for `recitara doctor` and for the page
*Check-up* of the settings alike. `CheckupBridge` never lets it contact a service on the internet by
itself: the finding then says whom it would take (`not_asked`), and there is a button for it. What to
do is said for a terminal (`remedy`); `model/checkup.py` knows the page of the window instead.

### Settings of a book

The Make page asks the few big questions itself. Everything else a person may choose is under *More
settings*, in groups that say how they stand (`Checking  on`). What a setting does, its limits and
its unit are in `domain/settings.py`, and both interfaces show those words. `model/book_settings.py`
adds what only a page needs: the group, a short label, the kind of control. **A new setting has to be
put into a group there or among `BIG_CHOICES`**; a test sees to it.

Every change goes through `ChoicesBridge.put`. If chapters no longer fit because of it, a message
says so, in the words of `contract/consequences.py`, with *Take it back* on it.

### The cast as an example of a page with parts

`CastBridge` has the list and one bridge each for what can be opened: `person` with its
`audition`, `timeline` and `voice`, and `transfer` for the dialog that brings voices from another
book. What a user can do to a character is in `contract/editing/characters.py`, each a function from
the character before to the one after, so that it can be worked out for the screen and again when
it is sent.

From a width of 920 on, the list and the panel stand next to each other. Below that the list has
the page to itself until somebody is opened. It then folds into a column of names, and Esc or *The
whole cast* unfolds it. Arrow keys go from one to the next and the panel follows; Space plays the
voice, Enter goes into the panel, Esc comes back, Ctrl+F searches. Tab stops only once in the list:
its rows are `reachable: …` one at a time.

A long novel has hundreds of characters, and a row takes some 5 ms to make. So the list is a
`LongList`: what is not in it as an item cannot be found among the children of anything. Ask for a
row by its number instead: `people.reveal(bridge.openRow)` makes it, if need be, and scrolls there.

The Script page is the largest user of it, and is split by what a part is about:

| Bridge | Has |
|---|---|
| `script.py` | which chapter and which line is open, and where the page is scrolled |
| `script_contents.py` | the bar above: chapters, and lines to check |
| `script_margins.py` | names, scenes and sounds, each at the height of its line |
| `script_note.py`, `script_sounds.py` | the one note that is open for writing |
| `script_edits.py` | every change, sent as `model/script_changes.py` describes it |
| `newcomer.py` | the form for somebody the reading missed; the Cast page has the same one |
| `script_view.py` | text, script and cast that belong together |

A long chapter has hundreds of names and notes, and QML makes only those in view. So their
height is worked out in Python first (`press/measure.py`), and a note that turns out otherwise
says so. Making things is what scrolling costs: keep what stands in a margin light.

### Tests

`tests/desktop` runs the real window without a screen against the real service, on a sample
shelf with fake voices. `open_window()` and `window` are fixtures; `window.show("cast", "the-c")`
opens a page, `window.item("Button", text="…")` finds something, `click`, `press` and `type` do
what they say, and `window.words()` is everything that can be read. A test fails if Qt complains
about anything. `test_window_pages.py` checks every page for things without a name for screen
readers and for things that do not fit into a small window. Rules are tested in `model/`, controls
in `qml/tst_controls.qml`.

Opening a window takes longer than anything a test does with it. So test a rule in `model/`, where
it takes no window at all, and what one can see in the window. Tests that only look can share one:
`lasting_window` opens it, `test_window_pages.py` shows how.

Never sleep. `wait_until(…)` goes on the moment something is true, however slow the computer, and
if that never happens, the failed test says what the window showed, what the service had been asked
and where every thread was. The tests run in several processes, on a computer with too much to do;
a wait that is only just long enough will be too short one day.

## Design

The idea is a stage manager's **prompt book**: the script in the middle, who speaks on the left,
what is heard on the right, and every actor's lines in their own highlighter.

- **The book gives the colour.** `model/cover.py` picks a book cloth from the title. It binds the
  spine on the left and tints the desk everything lies on. Books without a cover get one made of
  their title and a large punctuation mark: how print tells a voice what to do.
- **Signal colours mean one thing each**, like cue lights backstage. Green (`go`) makes a sound
  or sets work going, amber (`wait`) needs you, red (`stop`) went wrong. A button that does
  neither is `solid` or outlined, however important it is, and there is at most one `go` or
  `solid` in a group.
- **Three typefaces.** Besley for titles and names, a Clarendon as on Victorian playbills. Cabin
  for the interface. Literata only for words from the book, so that you always know who is
  talking: the author or the program.
- **Signs of origin.** Solid underline and quotation mark: from the book. Dotted: inferred.
  Double, with a pencil: your choice. Always with words for screen readers.
- **Voice colours** (`model/voice_colour.py`) are twelve hues, then the same hues with another
  underline. The name stands next to every line, so colour is only ever a help.
- Paper has square corners, things you press have round ones. No shadows, no gradients. Motion
  only shows what changed, and stops when the desktop or the user asks for less of it.
- **Letters** come in four sizes (`Theme.textM` and so on follow it, and so do buttons and fields).
  For a size that is not in `Theme`, use `Theme.sized(…)`. Pages have to work with the largest.
- **Themes**: light, dark, like the system, and *System colours* from the desktop's own palette.
  That one keeps the desktop's surfaces and moves what is written on them until it is legible.
  Whoever uses a new pair of colours adds it to `USED_PAIRS` in `model/palette.py`, and it is
  tested in every theme and on every cloth: 4.5:1 for words, 3:1 for shapes.

### Words

The button says what it does, and the message afterwards uses the same verb. Say *reading* (the
language model's pass), *cast*, *script*, *line*, *recording*, *voices*; never TTS, inference,
render, segment, utterance. British spelling. Errors say what happened and what to do next.

Text is shown with curly quotes and real dashes (`model/typeset.py`). Only the look changes:
what is spoken, and every offset, still comes from the file.

## Closing, and what goes on without a window

*When I close the window* has three answers: keep running only while a book is being made (the
default), keep running, quit. In the background the window is hidden and an icon stays in the
system tray, with progress, a line about the work, and a menu. **Without a tray the window is
minimised instead**, as on GNOME without the extension for it, so that nobody loses it; if the
tray vanishes later, the window comes back minimised.

- Quitting while something is worked on asks first: go on in the background, stop and quit, or
  cancel. Logging out never asks, and SIGTERM ends the window in order.
- If we are only there because of the work, we leave ten minutes after it is done. Until then a
  click on the notification opens the book.
- Notifications appear when work ends, fails or has a question, and the window is not in front.
  On Linux we speak to the desktop ourselves (`notifications.py`), elsewhere the tray icon does.
- Leaving waits up to three seconds for changes that are still on their way to the service.
- There is one window per data folder. A second start brings the first to the front, on Wayland
  with the activation token it was given, and may name a book to open.
- If the service goes away, a banner says so. The client starts it again after a crash; after
  somebody has ended it on purpose, a button does.

`window.json` in the data folder keeps the theme, these choices, the volume and the place of the
window. While a chapter plays, a hidden window does not leave.

## How fast

Measured on two virtual cores without a graphics card, with the sample shelf:

| | |
|---|---|
| Window on the screen | 0.9 to 1.6 s after the start; 2.3 s once, on the first start of all |
| Books in it, the service running | 0.1 to 0.5 s later |
| Books in it, the service not running | 2.5 to 3 s later; it is started meanwhile |
| Memory (proportional set size) | 230 MB with a graphics driver in software, whose buffers count as ours; 145 MB with Qt drawing by itself |

And with a real chapter of 63,000 characters, 227 lines, 27 scenes and 35 sounds in the whole
window, Qt drawing by itself; through a graphics driver in software about half as fast:

| | |
|---|---|
| Turning to it on the Script page, until it can be read | 0.2 to 0.35 s; 0.1 s when it was open before |
| Scrolling | 80 pictures a second; our own work for 40 pixels is 0.5 ms, and in one of twenty steps, when names and notes come into view, 6 to 8 ms |
| Changing who speaks a line, until it shows | 0.02 to 0.05 s |

A cast of 300 opens in 0.2 to 0.3 s, one of 12 in 0.15 to 0.25 s; going from one character to the
next takes 0.02 s. `test_window_cast.py` counts the rows that are made. Now and then something takes
0.04 to 0.12 s longer: then Qt collects its garbage, in one go, because its way of doing it bit by
bit has broken pages (`make_engine`).

Neither numpy nor scipy nor any other library that only the service needs is loaded.
