import QtQuick
import Recitara.Ui

// Words of the interface. Plain text on purpose: titles and names come from books, and a book
// may contain anything.
Text {
    color: Theme.ink
    font: Theme.body
    textFormat: Text.PlainText
    wrapMode: Text.Wrap
    linkColor: Theme.ink
    Accessible.role: Accessible.StaticText
    Accessible.name: text
}
