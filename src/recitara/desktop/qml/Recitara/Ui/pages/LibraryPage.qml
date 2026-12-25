pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The shelf: the book touched last with the one thing to do next, and all the others.
OpenPage {
    id: page

    required property LibraryBridge bridge
    // Books can be dropped on the shelf as well.
    required property NewBookBridge newBook

    function asked(book: var) {
        trash.book = book;
        trash.open();
    }

    Loaded {
        width: parent.width
        visible: !page.bridge.ready
        of: page.bridge
        what: "your books"

        Item {}
    }

    Empty {
        width: parent.width
        visible: page.bridge.ready && page.bridge.count === 0
        title: "Which book would you like to hear?"
        text: "Give Recitara a book, and it finds the characters, gives each a voice and reads every word aloud."

        Button {
            look: "solid"
            size: "large"
            symbol: "plus"
            text: "New audiobook"
            onClicked: page.navigation.openNew()
        }
    }

    Loader {
        width: parent.width
        active: page.bridge.ready && page.bridge.current.book !== undefined
        visible: active
        sourceComponent: CurrentBook {
            book: page.bridge.current
            onOpened: section => page.navigation.openBook(book.book, section)
            onTrashed: page.asked(book)
            onFolderWanted: page.bridge.openFolder(book.book)
        }
    }

    ColumnLayout {
        width: parent.width
        visible: page.bridge.ready && (page.bridge.count > 1 || page.bridge.trashcan.label !== "")
        spacing: Theme.gap4

        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: page.bridge.query === "" ? Theme.gap7 : 0
            spacing: Theme.gap5

            Heading {
                Layout.fillWidth: true
                visible: page.bridge.count > 1
                text: page.bridge.query === "" ? "Your other books" : "Books you searched for"
                font: Theme.heading
            }

            SearchField {
                Layout.preferredWidth: 280
                visible: page.bridge.searchable
                label: "Find a book"
                labelHidden: true
                placeholder: "Find a book"
                onEdited: text => page.bridge.search(text)
            }

            // Only there while there is something in it.
            Button {
                visible: page.bridge.trashcan.label !== ""
                look: "quiet"
                symbol: "trash"
                text: page.bridge.trashcan.label
                onClicked: thrownAway.open()
            }
        }

        Words {
            visible: page.bridge.count > 1 && shelf.count === 0
            text: "No title or author has these words in it."
            color: Theme.soft
        }

        Flow {
            id: grid

            readonly property int columns: Math.max(2, Math.floor((width + spacing) / (176 + spacing)))
            readonly property real bookWidth: Math.floor((width - (columns - 1) * spacing) / columns)

            Layout.fillWidth: true
            spacing: Theme.gap5

            Repeater {
                id: shelf

                model: page.bridge.others

                ShelfBook {
                    width: grid.bookWidth
                    onOpened: section => page.navigation.openBook(book, section)
                    onTrashed: page.asked({
                        book: book,
                        title: title
                    })
                    onFolderWanted: page.bridge.openFolder(book)
                }
            }
        }
    }

    ConfirmDialog {
        id: trash

        property var book: ({})

        title: "Move to the trash?"
        text: page.bridge.trashcan.beforeTrashing(book.title ?? "")
        yes: "Move to the trash"
        no: "Keep it"
        onAgreed: page.bridge.trash(book.book)
    }

    TrashDialog {
        id: thrownAway

        bridge: page.bridge.trashcan
        onDeletionWanted: (entry, title) => {
            farewell.entry = entry;
            farewell.name = title;
            farewell.open();
        }
        onClearingWanted: clearing.open()
    }

    ConfirmDialog {
        id: farewell

        property string entry
        property string name

        title: "Delete “" + name + "” for good?"
        text: page.bridge.trashcan.beforeDeleting(entry)
        yes: "Delete it for good"
        no: "Keep it"
        onAgreed: page.bridge.trashcan.delete(entry)
    }

    ConfirmDialog {
        id: clearing

        title: "Empty the trash?"
        text: page.bridge.trashcan.beforeEmptying
        yes: "Empty the trash"
        no: "Keep everything"
        onAgreed: page.bridge.trashcan.clear()
    }

    BookDrop {
        parent: page
        bridge: page.newBook
    }
}
