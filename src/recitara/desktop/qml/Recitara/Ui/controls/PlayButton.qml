pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// Makes a sound: green, and round. The page says what `state` its sound is in; see
// bridge/loudspeaker.py.
T.Button {
    id: control

    // What will be heard, e.g. "Mrs. Umney". Completes "Play …" and "Pause …".
    required property string what
    // "idle", "loading", "playing" or "paused"
    property string sound: "idle"
    // "small", "medium" or "large"
    property string size: "medium"

    readonly property bool playing: sound === "playing"
    readonly property bool loading: sound === "loading"
    readonly property bool filled: playing || size === "large"
    readonly property color colour: filled ? Theme.goWords : Theme.go

    implicitHeight: size === "small" ? 32 : size === "large" ? 56 : 40
    implicitWidth: text === "" ? implicitHeight : implicitContentWidth + leftPadding + rightPadding
    leftPadding: text === "" ? 0 : Theme.gap4
    rightPadding: text === "" ? 0 : 20
    hoverEnabled: true
    opacity: enabled ? 1 : 0.45
    font: size === "small" ? Theme.smallStrong : Theme.strong
    // The name has to contain the words that can be seen, for people who speak to buttons.
    Accessible.name: text !== "" && !playing ? text + ": " + what : (playing ? "Pause " : "Play ") + what

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    contentItem: RowLayout {
        spacing: Theme.gap2

        Item {
            id: symbol

            readonly property int symbolSize: control.size === "small" ? 14 : control.size === "large" ? 24 : 18

            Layout.alignment: Qt.AlignCenter
            implicitWidth: symbolSize
            implicitHeight: symbolSize

            Icon {
                visible: !control.loading
                // A triangle looks centred a little to the right of its middle.
                x: control.playing ? 0 : symbol.symbolSize / 24
                name: control.playing ? "pause" : "play"
                filled: true
                size: symbol.symbolSize
                color: control.colour
            }

            Loader {
                active: control.loading
                sourceComponent: Spinner {
                    size: symbol.symbolSize
                    color: control.colour
                }
            }
        }

        Words {
            Layout.alignment: Qt.AlignVCenter
            visible: text !== ""
            text: control.text === "" ? "" : control.playing ? "Pause" : control.text
            color: control.colour
            font: control.font
            wrapMode: Text.NoWrap
            Accessible.ignored: true
        }
    }

    background: Rectangle {
        radius: height / 2
        color: control.filled ? (control.hovered ? Theme.goHover : Theme.go) : (control.hovered ? Theme.goTint : Theme.page)
        border.width: control.filled ? 0 : Theme.line
        border.color: Theme.go
    }

    FocusRing {
        shown: control.visualFocus
        corner: control.height / 2
    }
}
