import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Keeps a chapter within reach when it plays on while you look at something else.
RowLayout {
    id: playing

    required property Loudspeaker loudspeaker
    // The book that is open, if any. The title of another one is said, too.
    property string openBook: ""
    property color color: Theme.clothWords

    signal opened

    readonly property bool elsewhere: loudspeaker.of !== "" && loudspeaker.book !== openBook
    readonly property bool on: loudspeaker.state === "playing"

    spacing: Theme.gap1

    IconButton {
        label: playing.on ? "Pause" : "Play on"
        symbol: playing.on ? "pause" : "play"
        filled: true
        color: playing.color
        onClicked: playing.loudspeaker.playOrPause()
    }

    Link {
        Layout.fillWidth: true
        text: playing.loudspeaker.title + (playing.elsewhere ? ", " + playing.loudspeaker.of : "")
        font: Theme.strong
        color: playing.color
        onClicked: playing.opened()
    }
}
