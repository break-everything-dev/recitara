import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// A way out of the book, at the foot of its spine.
T.Button {
    id: link

    property string symbol: ""

    implicitWidth: 160
    implicitHeight: Theme.control
    leftPadding: Theme.gap3
    hoverEnabled: true
    Accessible.role: Accessible.Link
    Accessible.name: text

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    contentItem: Item {
        Icon {
            id: icon

            anchors.verticalCenter: parent.verticalCenter
            name: link.symbol
            color: Theme.clothWords
        }

        Words {
            anchors.left: icon.right
            anchors.leftMargin: Theme.gap2
            anchors.verticalCenter: parent.verticalCenter
            text: link.text
            color: Theme.clothWords
            font: Theme.strong
            Accessible.ignored: true
        }
    }

    background: Rectangle {
        radius: Theme.round
        color: link.hovered || link.down ? Theme.clothHover : "transparent"
    }

    FocusRing {
        shown: link.visualFocus
        distance: -5
        border.color: Theme.clothWords
    }
}
