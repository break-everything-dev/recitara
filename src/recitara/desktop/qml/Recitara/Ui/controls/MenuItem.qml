import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// One thing to do in a menu.
T.MenuItem {
    id: control

    property string symbol: ""
    // Shown on the right, e.g. StandardKey.Copy or "Ctrl+,". The menu does not listen for it.
    property var keys: undefined
    // Cannot be taken back.
    property bool grave: false

    readonly property color wordColour: grave ? Theme.stop : Theme.ink

    implicitWidth: implicitContentWidth + leftPadding + rightPadding
    implicitHeight: visible ? Theme.sized(36) : 0
    height: implicitHeight
    horizontalPadding: Theme.gap3
    hoverEnabled: true
    opacity: enabled ? 1 : 0.5
    font: Theme.body
    Accessible.name: text

    // Placed by hand: a layout would shift each line a little to make its words fit.
    contentItem: Item {
        implicitWidth: words.x + words.implicitWidth + (keysLine.visible ? Theme.gap5 + keysLine.implicitWidth : 0) + (more.visible ? Theme.gap5 + more.width : 0)

        Icon {
            anchors.verticalCenter: parent.verticalCenter
            visible: control.symbol !== "" || control.checkable
            name: control.checkable ? "check" : control.symbol
            opacity: control.checkable && !control.checked ? 0 : 1
            color: control.wordColour
        }

        Words {
            id: words

            anchors.verticalCenter: parent.verticalCenter
            x: control.symbol !== "" || control.checkable ? Theme.icon + Theme.gap3 : 0
            width: Math.min(implicitWidth, parent.width - x)
            text: control.text
            font: control.font
            color: control.wordColour
            wrapMode: Text.NoWrap
            elide: Text.ElideRight
            Accessible.ignored: true
        }

        Words {
            id: keysLine

            anchors.right: parent.right
            anchors.baseline: words.baseline
            visible: text !== ""
            text: shortcut.nativeText
            font: Theme.small
            color: Theme.soft
            wrapMode: Text.NoWrap
            Accessible.ignored: true

            Shortcut {
                id: shortcut

                enabled: false
                sequences: control.keys === undefined ? [] : [control.keys]
            }
        }

        Icon {
            id: more

            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            visible: control.subMenu !== null
            name: "chevron-right"
            color: Theme.soft
        }
    }

    background: Rectangle {
        radius: 4
        color: control.highlighted || control.down ? Theme.veil : "transparent"
    }
}
