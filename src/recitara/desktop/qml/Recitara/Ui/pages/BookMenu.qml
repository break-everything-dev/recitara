import QtQuick
import Recitara.Ui

// What can be done with a book from the shelf.
Menu {
    id: control

    property bool damaged: false

    signal sectionWanted(string section)
    signal folderWanted
    signal trashed

    MenuItem {
        visible: !control.damaged
        symbol: "book-open"
        text: "Open the text"
        onTriggered: control.sectionWanted("text")
    }
    MenuItem {
        visible: !control.damaged
        symbol: "users"
        text: "Open the cast"
        onTriggered: control.sectionWanted("cast")
    }
    MenuItem {
        visible: !control.damaged
        symbol: "headphones"
        text: "Listen"
        onTriggered: control.sectionWanted("listen")
    }
    MenuItem {
        visible: !control.damaged
        symbol: "folder-open"
        text: "Show the finished files"
        onTriggered: control.folderWanted()
    }
    MenuLine {
        visible: !control.damaged
        height: visible ? implicitHeight : 0
    }
    MenuItem {
        symbol: "trash"
        text: "Move to the trash…"
        onTriggered: control.trashed()
    }
}
