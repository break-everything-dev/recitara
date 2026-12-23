import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// One word of several that can be switched on, in a Flow.
T.Button {
    id: chip

    property bool on: false

    implicitWidth: implicitContentWidth + leftPadding + rightPadding
    implicitHeight: Theme.sized(30)
    horizontalPadding: 11
    hoverEnabled: true
    opacity: enabled ? 1 : 0.45
    Accessible.role: Accessible.CheckBox
    Accessible.name: text
    Accessible.checkable: true
    Accessible.checked: on

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    contentItem: Words {
        text: chip.text
        color: chip.on ? Theme.solidWords : Theme.ink
        verticalAlignment: Text.AlignVCenter
        wrapMode: Text.NoWrap
        Accessible.ignored: true
    }

    background: Rectangle {
        radius: height / 2
        color: chip.on ? Theme.solid : Theme.page
        border.width: Theme.line
        border.color: chip.on ? Theme.solid : chip.hovered ? Theme.ink : Theme.edge
    }

    FocusRing {
        shown: chip.visualFocus
        corner: chip.height / 2
    }
}
