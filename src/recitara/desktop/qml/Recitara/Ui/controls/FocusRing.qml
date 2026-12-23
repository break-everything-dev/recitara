import QtQuick
import Recitara.Ui

// Shows where the keyboard is: a ring a little outside of what has the focus.
Rectangle {
    property bool shown: false
    property real corner: Theme.round
    property real distance: 2

    anchors.fill: parent
    anchors.margins: -distance - border.width
    visible: shown
    radius: corner > 0 ? corner + distance + 1 : 3
    color: "transparent"
    border.width: 3
    border.color: Theme.focus
    z: 1
}
