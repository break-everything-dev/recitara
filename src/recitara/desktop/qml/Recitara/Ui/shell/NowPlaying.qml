import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Keeps a chapter within reach when it plays on while you look at something else.
RowLayout {
    id: playing

    required property Loudspeaker loudspeaker

    signal opened

    readonly property bool on: loudspeaker.state === "playing"

    spacing: Theme.gap1

    IconButton {
        label: playing.on ? "Pause" : "Play on"
        symbol: playing.on ? "pause" : "play"
        filled: true
        color: Theme.clothWords
        onClicked: playing.loudspeaker.playOrPause()
    }

    Link {
        Layout.fillWidth: true
        text: playing.loudspeaker.title
        font: Theme.strong
        color: Theme.clothWords
        onClicked: playing.opened()
    }
}
