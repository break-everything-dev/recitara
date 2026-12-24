pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// A button without words. `label` says what it does, to the mouse and to a screen reader.
T.Button {
    id: control

    required property string label
    required property string symbol
    // The key that does the same, for the tip.
    property string keys: ""
    property bool filled: false
    property color color: Theme.ink
    property real iconSize: small ? 16 : 20
    property bool small: false
    // On a coloured ground, a veil of the colour of the symbol fits better.
    property color veil: Qt.alpha(color, down ? 0.2 : 0.12)

    implicitWidth: small ? Theme.controlSmall : Theme.control
    implicitHeight: implicitWidth
    hoverEnabled: true
    opacity: enabled ? 1 : 0.4
    Accessible.name: label

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    contentItem: Item {
        Icon {
            anchors.centerIn: parent
            name: control.symbol
            filled: control.filled
            size: control.iconSize
            color: control.color
        }
    }

    background: Rectangle {
        radius: Theme.round
        color: control.hovered || control.down ? control.veil : "transparent"
    }

    FocusRing {
        shown: control.visualFocus
        distance: 0
    }

    Loader {
        active: control.hovered || control.visualFocus
        sourceComponent: Tip {
            parent: control
            text: control.keys === "" ? control.label : control.label + " (" + control.keys + ")"
            visible: (control.hovered || control.visualFocus) && !control.down
        }
    }
}
