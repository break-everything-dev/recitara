import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// Thin until the mouse is on it. It never covers words: Scroll leaves room for it.
T.ScrollBar {
    id: control

    implicitWidth: implicitContentWidth + leftPadding + rightPadding
    implicitHeight: implicitContentHeight + topPadding + bottomPadding
    padding: 2
    visible: policy !== T.ScrollBar.AlwaysOff && size < 1.0
    minimumSize: orientation === Qt.Horizontal ? 32 / Math.max(32, width) : 32 / Math.max(32, height)
    hoverEnabled: true

    contentItem: Rectangle {
        implicitWidth: 8
        implicitHeight: 8
        radius: 4
        color: control.pressed ? Theme.ink : Theme.edge
        opacity: control.pressed || control.hovered ? 1 : control.active ? 0.8 : 0.45

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.quick
            }
        }
    }
}
