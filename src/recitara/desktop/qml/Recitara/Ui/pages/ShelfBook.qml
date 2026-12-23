import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// A book on the shelf: its cover, where it stands, and a menu.
T.Button {
    id: shelved

    // One row of LibraryBridge.others.
    required property string book
    required property string title
    required property string author
    required property var binding
    required property string cover
    required property string problem
    required property string status
    required property string section
    required property int progress
    required property bool working
    required property real share
    required property bool unsized
    required property string timeLeft

    signal opened(string section)
    signal trashed
    signal folderWanted

    readonly property bool damaged: problem !== ""

    implicitWidth: 188
    implicitHeight: picture.height + Theme.gap3 + words.implicitHeight
    hoverEnabled: true
    Accessible.role: damaged ? Accessible.StaticText : Accessible.Link
    Accessible.name: title + (author !== "" ? " by " + author : "") + ". " + (damaged ? problem : status)
    onClicked: if (!damaged)
        opened(section)

    HoverHandler {
        cursorShape: shelved.damaged ? Qt.ArrowCursor : Qt.PointingHandCursor
    }

    contentItem: Item {
        Cover {
            id: picture

            width: shelved.width
            binding: shelved.binding
            author: shelved.author
            picture: shelved.cover
            opacity: shelved.damaged ? 0.5 : 1

            FocusRing {
                shown: shelved.visualFocus
                corner: 3
            }
        }

        Column {
            id: words

            anchors.top: picture.bottom
            anchors.topMargin: Theme.gap3
            width: parent.width - more.width
            spacing: Theme.gap2

            Words {
                width: parent.width
                text: shelved.damaged ? shelved.problem : shelved.status
                font.family: Theme.uiFamily
                font.pixelSize: shelved.damaged ? Theme.textS : Theme.textM
                font.weight: shelved.damaged ? Font.Normal : Font.DemiBold
                font.underline: shelved.hovered && !shelved.damaged
                color: shelved.damaged ? Theme.stop : Theme.ink
                Accessible.ignored: true
            }

            Steps {
                width: Math.min(parent.width, 112)
                visible: !shelved.damaged && !shelved.working
                done: shelved.progress
            }

            Progress {
                width: parent.width
                visible: shelved.working
                label: shelved.status
                value: shelved.share
                unknown: shelved.unsized
            }

            Words {
                width: parent.width
                visible: text !== ""
                text: shelved.timeLeft
                font: Theme.small
                color: Theme.soft
                Accessible.ignored: true
            }
        }

        IconButton {
            id: more

            anchors.top: picture.bottom
            anchors.topMargin: Theme.gap2
            anchors.right: parent.right
            anchors.rightMargin: -6
            small: true
            iconSize: 18
            label: "More for “" + shelved.title + "”"
            symbol: "ellipsis"
            color: Theme.soft
            onClicked: choices.openUnder(more)
        }
    }

    BookMenu {
        id: choices

        damaged: shelved.damaged
        onSectionWanted: section => shelved.opened(section)
        onTrashed: shelved.trashed()
        onFolderWanted: shelved.folderWanted()
    }

    ContextMenu {
        menu: choices
    }
}
