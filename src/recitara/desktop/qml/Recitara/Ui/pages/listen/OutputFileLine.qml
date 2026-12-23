import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// A finished file: it can be dragged into the file manager or another program, and has a menu.
T.ItemDelegate {
    id: line

    required property string name
    required property string size
    required property string address

    signal copyWanted
    signal folderWanted

    width: parent?.width ?? 0
    implicitHeight: Theme.sized(38)
    hoverEnabled: true
    activeFocusOnTab: true
    Accessible.role: Accessible.ListItem
    Accessible.name: name + ", " + size
    Accessible.description: "Opens a menu"
    onClicked: choices.popup(line, Theme.gap4, height)

    Drag.dragType: Drag.Automatic
    Drag.active: hand.active
    Drag.supportedActions: Qt.CopyAction
    Drag.mimeData: ({
            "text/uri-list": line.address
        })

    DragHandler {
        id: hand

        // The line stays where it is; only the file travels.
        target: null
    }

    HoverHandler {
        cursorShape: Qt.OpenHandCursor
    }

    contentItem: Item {
        Icon {
            id: symbol

            x: Theme.gap1
            anchors.verticalCenter: parent.verticalCenter
            name: "audio-waveform"
            color: Theme.soft
        }

        Words {
            anchors.left: symbol.right
            anchors.leftMargin: Theme.gap3
            anchors.right: amount.left
            anchors.rightMargin: Theme.gap3
            anchors.verticalCenter: parent.verticalCenter
            text: line.name
            font: Theme.strong
            wrapMode: Text.NoWrap
            elide: Text.ElideMiddle
            Accessible.ignored: true
        }

        Words {
            id: amount

            anchors.right: parent.right
            anchors.rightMargin: Theme.gap1
            anchors.verticalCenter: parent.verticalCenter
            text: line.size
            color: Theme.soft
            Accessible.ignored: true
        }
    }

    background: Rectangle {
        color: line.hovered || line.down ? Theme.hover : "transparent"

        Rectangle {
            width: parent.width
            height: 1
            color: Theme.hair
        }
    }

    FocusRing {
        shown: line.visualFocus
        corner: 0
        distance: -4
    }

    Menu {
        id: choices

        MenuItem {
            symbol: "copy"
            text: "Copy to a folder…"
            onTriggered: line.copyWanted()
        }
        MenuItem {
            symbol: "folder-open"
            text: "Show it in its folder"
            onTriggered: line.folderWanted()
        }
    }

    ContextMenu {
        menu: choices
    }
}
