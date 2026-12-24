pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Bridge
import Recitara.Ui

// One attribute of a voice in a line; opened, the reasons for it and a way to change it.
ColumnLayout {
    id: row

    required property string attribute
    required property string label
    required property string words
    required property string basis
    required property string reason
    required property var quotes
    required property var value

    required property VoiceBridge voice

    readonly property bool open: voice.opened === attribute
    readonly property int indent: Theme.sized(72)

    signal placeOpened(int chapter, int start)
    signal revealed(Item item)

    spacing: 0

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 1
        color: Theme.hair
    }

    T.Button {
        id: head

        Layout.fillWidth: true
        implicitHeight: Math.max(Theme.sized(42), implicitContentHeight + 2 * Theme.gap2)
        hoverEnabled: true
        Accessible.name: row.label + ": " + (row.words === "" ? "" : row.words + ", ") + Known.labels[row.basis].toLowerCase()
        Accessible.checkable: true
        Accessible.checked: row.open
        onClicked: row.voice.toggle(row.attribute)
        Keys.onRightPressed: if (!row.open)
            row.voice.toggle(row.attribute)
        Keys.onLeftPressed: if (row.open)
            row.voice.toggle(row.attribute)

        HoverHandler {
            cursorShape: Qt.PointingHandCursor
        }

        contentItem: RowLayout {
            spacing: Theme.gap2

            Words {
                Layout.preferredWidth: row.indent - parent.spacing
                text: row.label
                color: Theme.soft
                wrapMode: Text.NoWrap
                Accessible.ignored: true
            }

            Words {
                Layout.fillWidth: true
                text: row.words
                font.family: Theme.uiFamily
                font.pixelSize: Theme.textM
                font.weight: Font.DemiBold
                font.underline: head.hovered
                Accessible.ignored: true
            }

            BasisLabel {
                basis: row.basis
            }

            Icon {
                name: "chevron-down"
                size: 16
                color: Theme.soft
                rotation: row.open ? 180 : 0

                Behavior on rotation {
                    NumberAnimation {
                        duration: Theme.quick
                    }
                }
            }
        }

        FocusRing {
            shown: head.visualFocus
            distance: 0
        }
    }

    Loader {
        Layout.fillWidth: true
        Layout.leftMargin: row.width < 340 ? 0 : row.indent
        active: row.open
        visible: active
        onLoaded: arrival.start()
        sourceComponent: ColumnLayout {
            spacing: Theme.gap4

            Evidence {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap1
                basis: row.basis
                reason: row.reason
                quotes: row.quotes
                linked: true
                onOpened: quote => row.placeOpened(quote.chapter, quote.start)
            }

            AttributeControl {
                Layout.fillWidth: true
                Layout.bottomMargin: Theme.gap4
                attribute: row.attribute
                value: row.value
                voice: row.voice
            }
        }
    }

    Timer {
        id: arrival

        // By then it is as high as it is going to be.
        interval: 50
        onTriggered: row.revealed(row)
    }
}
