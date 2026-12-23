import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// Something most people do not need to see, behind a line that says what it is.
ColumnLayout {
    id: disclosure

    required property string label
    // How much there is, next to the label, and the whole of it for screen readers.
    property string note: ""
    property string told: label
    property bool open: false
    default property alias content: body.data

    spacing: Theme.gap3

    T.Button {
        id: control

        implicitWidth: implicitContentWidth + Theme.gap2
        implicitHeight: 28
        hoverEnabled: true
        Accessible.role: Accessible.Button
        Accessible.name: disclosure.told
        Accessible.checkable: true
        Accessible.checked: disclosure.open
        onClicked: disclosure.open = !disclosure.open
        Keys.onRightPressed: disclosure.open = true
        Keys.onLeftPressed: disclosure.open = false

        HoverHandler {
            cursorShape: Qt.PointingHandCursor
        }

        contentItem: Row {
            spacing: Theme.gap2

            Icon {
                anchors.verticalCenter: parent.verticalCenter
                name: "play"
                size: 11
                filled: true
                rotation: disclosure.open ? 90 : 0

                Behavior on rotation {
                    NumberAnimation {
                        duration: Theme.quick
                    }
                }
            }

            Words {
                anchors.verticalCenter: parent.verticalCenter
                text: disclosure.label
                font.family: Theme.uiFamily
                font.pixelSize: Theme.textM
                font.weight: Font.DemiBold
                font.underline: control.hovered
                wrapMode: Text.NoWrap
                Accessible.ignored: true
            }

            Words {
                anchors.verticalCenter: parent.verticalCenter
                visible: text !== ""
                text: disclosure.note
                color: Theme.soft
                wrapMode: Text.NoWrap
                Accessible.ignored: true
            }
        }

        FocusRing {
            shown: control.visualFocus
        }
    }

    ColumnLayout {
        id: body

        Layout.fillWidth: true
        visible: disclosure.open
        spacing: Theme.gap3
    }
}
