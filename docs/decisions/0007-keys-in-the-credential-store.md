# 7. Keys live in the system's credential store

**Status:** accepted

**Context.** A key for a paid service costs money in the wrong hands. In a plain file it is copied by
every backup and every tool that syncs a folder, any program of the same user can read it, and it
outlives the program. Systems have a place for such things: the Secret Service on Linux (KWallet,
GNOME Keyring, KeePassXC), the Keychain on macOS, the Credential Manager on Windows.

**Decision.** `project/vault.py` keeps keys there, through the `keyring` library. `config.json` holds
only their names, so that Recitara can say which keys there are without opening the store. We name
the three stores ourselves and do not let the library choose, because it would also accept one that
writes plain text.

Where there is no such store, on a server or in a container, a key is refused until somebody agrees
to a file that only they can read (`--in-file`, or a switch in the settings). Environment variables
work everywhere and are never written down. Keys that lie in the file move as soon as there is a
store.

A locked store may ask its owner, so it is asked late (when a service is really used), once per
change, in a thread of its own, and is given up after a while. Nothing is locked meanwhile, and the
background service does not wait for it when it starts. That an engine's key cannot be read
must never keep another engine from working.

**Consequences.** Ten more packages, all under permissive licences. A key that was stored on a desktop
cannot be read from a session without one; the message says which variable to set. Each data folder
(`RECITARA_HOME`) has its own entries. `RECITARA_KEY_STORE=off` keeps Recitara away from the store;
the tests set it.
