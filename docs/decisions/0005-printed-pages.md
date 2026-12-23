# 5. Chapters are printed as pictures, in Python

**Status:** accepted

**Context.** The Script page and the player show a chapter as a page of a book: strokes of a
highlighter below the words, four kinds of underlines, waves, a frame around one line, words
that light up, notes beside their lines in both margins. A chapter may have 60,000 characters
and hundreds of lines. Every place on the page has to lead back to a place in `Chapter.text`,
although the page shows curly quotes and shorter dashes. And it has to scroll without a hitch.

**Decision.** `desktop/press` lays out the whole chapter with Qt's own `QTextLayout` and paints
it with `QPainter`, in strips of 256 pixels, and only those in view. An image provider hands the
strips to QML, whose scene graph moves them. Beside the pictures, one invisible item for every
line in view holds the keyboard and tells screen readers what is written there.

**Measured** with a chapter of 63,000 characters and 227 lines, on two virtual cores without a
graphics card, in milliseconds, with one dot to a pixel and with four:

| | |
|---|---|
| Laying out the chapter | 80 to 90 |
| From the data to the page on the screen | 110 to 160 |
| Painting a strip | 1.1 to 1.8; 2.5 to 3 at 200 % |
| Our work for a step of 40 pixels while scrolling | 0.3 to 0.4; 5 to 9 when a new strip comes |
| Lighting up other words | 2 to 7 |

**Alternatives**, tried with the same text:

- *A rich `TextEdit` for every paragraph.* As quick, but Qt Quick only knows solid underlines,
  tints fill the whole height of a line, words cannot be marked across paragraphs, and the
  places of lines are only known once QML has made them.
- *A `QQuickPaintedItem` in Python.* As quick, but Qt calls it in the thread that draws. When the
  window's thread waits for that one while it holds Python's lock, for instance to take a
  picture of the window, both wait for ever. We saw it happen.
- *One `Text` for every line of print, with rectangles around it.* Sharp at every scale without
  our help, but some hundred items for a view, and the geometry is needed in Python all the same.

**Consequences.** Every place is known from the start: notes find their lines, and the scroll
bar tells the truth. The look of the page is code, not markup; `python -m
recitara.desktop.gallery` has a page with everything on it. Pictures must have exactly the dots
of the screen, so a strip is a whole number of dots high and wide at every scale. No Python may
run in the thread that draws: use image providers, never painted items.
