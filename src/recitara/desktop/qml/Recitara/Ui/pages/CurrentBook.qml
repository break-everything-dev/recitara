import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// The book touched last, lying on the desk, with the one thing to do next.
Item {
    id: current

    // A row of LibraryBridge.
    required property var book

    signal opened(string section)
    signal trashed
    signal folderWanted

    readonly property bool narrow: width < 840
    readonly property int titleSize: Math.max(32, Math.min(52, Math.round(width * 0.045)))
    readonly property int inset: narrow ? Theme.gap5 : Theme.gap6

    implicitHeight: cover.height + inset

    Rectangle {
        y: Math.round(cover.height * 0.24)
        width: parent.width
        height: parent.height - y
        color: Theme.page
    }

    Cover {
        id: cover

        x: current.inset
        width: current.narrow ? 176 : 272
        binding: current.book.binding
        author: current.book.author
        picture: current.book.cover

        TapHandler {
            onTapped: current.opened(current.book.section)
        }

        HoverHandler {
            cursorShape: Qt.PointingHandCursor
        }
    }

    ColumnLayout {
        anchors.left: cover.right
        anchors.leftMargin: current.narrow ? Theme.gap5 : Theme.gap7
        anchors.right: parent.right
        anchors.rightMargin: current.inset
        anchors.bottom: cover.bottom
        spacing: Theme.gap2

        Heading {
            Layout.fillWidth: true
            level: 1
            text: current.book.title
            tightness: 1.05
            font: Qt.font({
                family: Theme.titleFamily,
                weight: Font.Bold,
                pixelSize: current.titleSize,
                letterSpacing: -0.015 * current.titleSize
            })
            maximumLineCount: 3
            elide: Text.ElideRight
        }

        Words {
            Layout.fillWidth: true
            visible: text !== ""
            text: current.book.author
            font: Theme.large
            color: Theme.soft
        }

        Words {
            Layout.fillWidth: true
            Layout.topMargin: Theme.gap4
            text: current.book.status
            font: Theme.large
        }

        Steps {
            Layout.preferredWidth: 144
            visible: !current.book.working
            done: current.book.progress
        }

        Progress {
            Layout.preferredWidth: 288
            visible: current.book.working
            label: current.book.status
            value: current.book.share
            unknown: current.book.unsized
        }

        Words {
            visible: text !== ""
            text: current.book.timeLeft
            color: Theme.soft
        }

        RowLayout {
            Layout.topMargin: Theme.gap4
            spacing: Theme.gap2

            Button {
                look: "solid"
                size: "large"
                text: current.book.action
                onClicked: current.opened(current.book.section)
            }

            IconButton {
                id: more

                label: "More for this book"
                symbol: "ellipsis"
                color: Theme.soft
                onClicked: choices.openUnder(more)
            }
        }
    }

    BookMenu {
        id: choices

        onSectionWanted: section => current.opened(section)
        onTrashed: current.trashed()
        onFolderWanted: current.folderWanted()
    }

    ContextMenu {
        menu: choices
    }
}
