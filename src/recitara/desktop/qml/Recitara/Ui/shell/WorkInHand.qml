import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// What is being done for the open book, on its spine: how far, how long, and a way to stop it.
T.Button {
    id: work

    property string timeLeft: ""
    property real share: 0
    property bool unknown: false

    signal stopped

    implicitWidth: 180
    implicitHeight: column.implicitHeight + 2 * Theme.gap2
    padding: Theme.gap2
    leftPadding: Theme.gap3
    rightPadding: Theme.gap1
    hoverEnabled: true
    Accessible.name: text + (timeLeft !== "" ? ", " + timeLeft : "")

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    contentItem: Item {
        ColumnLayout {
            id: column

            width: parent.width
            spacing: Theme.gap1

            RowLayout {
                Layout.fillWidth: true
                spacing: 0

                Words {
                    Layout.fillWidth: true
                    text: work.text
                    font: Theme.smallStrong
                    color: Theme.clothWords
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    Accessible.ignored: true
                }

                IconButton {
                    Layout.alignment: Qt.AlignTop
                    Layout.topMargin: -Theme.gap1
                    Layout.bottomMargin: -Theme.gap1
                    small: true
                    label: "Stop"
                    symbol: "square"
                    iconSize: 14
                    color: Theme.clothWords
                    onClicked: work.stopped()
                }
            }

            Progress {
                Layout.fillWidth: true
                Layout.rightMargin: Theme.gap2
                label: work.text
                value: work.share
                unknown: work.unknown
                color: Theme.clothWords
                track: Qt.alpha(Theme.clothWords, 0.25)
            }

            Words {
                Layout.fillWidth: true
                visible: text !== ""
                text: work.timeLeft
                font: Theme.small
                color: Theme.clothSoft
                Accessible.ignored: true
            }
        }
    }

    background: Rectangle {
        radius: Theme.round
        color: work.hovered || work.down ? Theme.clothHover : "transparent"
    }

    FocusRing {
        shown: work.visualFocus
        distance: -5
        border.color: Theme.clothWords
    }
}
