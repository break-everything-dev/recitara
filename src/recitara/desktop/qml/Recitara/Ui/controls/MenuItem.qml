import QtQuick
import QtQuick.Layouts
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
    implicitHeight: visible ? 36 : 0
    height: implicitHeight
    horizontalPadding: Theme.gap3
    hoverEnabled: true
    opacity: enabled ? 1 : 0.5
    font: Theme.body
    Accessible.name: text

    contentItem: RowLayout {
        spacing: Theme.gap3

        Icon {
            visible: control.symbol !== "" || control.checkable
            name: control.checkable ? "check" : control.symbol
            opacity: control.checkable && !control.checked ? 0 : 1
            color: control.wordColour
        }

        Words {
            Layout.fillWidth: true
            text: control.text
            font: control.font
            color: control.wordColour
            wrapMode: Text.NoWrap
            elide: Text.ElideRight
            Accessible.ignored: true
        }

        Words {
            Layout.leftMargin: Theme.gap5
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
