# 3. MIT core, with copyleft and restricted parts kept at arm's length

**Status:** accepted

**Context.** Several good tools are GPL (Piper's current engine, eSpeak NG) and many good
speech models forbid commercial use.

**Decision.** The core is MIT and depends only on permissively licensed packages. Copyleft
tools are optional and either run as separate programs or are installed by the user's own
choice. Every engine declares its licence in `EngineInfo.licence`, shown in the interface.
Bundled or fetched sounds must be CC0 or public domain, with source and author recorded.

**Consequences.** People can redistribute their audiobooks without surprises, as long as
they pick an engine whose licence allows it; the interface tells them which do.
