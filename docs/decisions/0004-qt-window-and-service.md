# 4. A Qt window and a background service, no web app

**Status:** accepted. Replaces the web app of the first version.

**Context.** The first interface was a web page served by the program and shown in the
browser. It needed Node.js to build, a second language and a browser to run, could not sit in
the system tray, and looked like nothing else on the desktop. A book takes hours to record, so
the work must go on when the window is closed, and somebody at a terminal should see and steer
the same work.

**Decision.** One background process, the *service*, does the work and owns the queue of
jobs. The Qt window and the command line are its clients and speak the same small HTTP API
with it, on `127.0.0.1` and with a secret token. The first client starts the service; it ends
by itself when nobody needs it.

The window is written in QML, with Python (Qt for Python) behind it, on controls of our own
built from `QtQuick.Templates`. Our sister project Akroa does the same with C++; here the
domain is Python, and a second language would only have to repeat it.

**Alternatives.**

- *Everything in one process.* Simpler, but speech models and analysis hold Python's global
  lock and would make the window stutter; a crash in a native library would take the window
  along; and the command line could not take part.
- *The web page in a Qt window.* Quick, but it is a browser in all but name.
- *Qt Widgets.* The script page is a typeset book with notes in both margins and coloured
  lines, which QML does well and widgets do not.

**Consequences.** Closing the window costs nothing, and its memory is freed when it quits.
Every use case needs a route and a client method besides the function that does the work.
Qt for Python is a large download and an optional extra, so that servers can do without. Qt is
used under the LGPL; its GPL-only modules (Charts, Graphs, Virtual Keyboard and others) are
off limits.
