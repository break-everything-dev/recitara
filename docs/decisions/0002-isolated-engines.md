# 2. Heavy speech engines run in their own environment

**Status:** accepted

**Context.** Neural speech packages pin conflicting versions of torch and transformers.
Installing two of them in one environment usually breaks one.

**Decision.** Light engines (Kokoro, Piper, system voices) are ordinary optional extras.
Heavy ones get a private virtual environment under the user's data directory, created by
`recitara engines install <id>`, and are driven as a subprocess over a small JSON-lines
protocol on stdin/stdout.

**Consequences.** Any number of engines can coexist, a crash in one cannot take the app
down, and removing one means deleting a folder. The price is a small protocol to maintain.
