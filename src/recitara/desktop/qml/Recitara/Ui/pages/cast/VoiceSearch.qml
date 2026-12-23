import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// A changed description finds its voice by itself; this says so and lets you hear it. If the
// voice fits the words and still is not the one, another can be asked for.
ColumnLayout {
    id: part

    required property VoiceBridge voice
    required property AuditionBridge audition
    required property bool locked

    spacing: Theme.gap3

    Paragraph {
        Layout.fillWidth: true
        text: part.voice.searchWords
        color: part.locked ? Theme.soft : Theme.ink
        Accessible.role: Accessible.AlertMessage
    }

    Flow {
        Layout.fillWidth: true
        visible: !part.locked
        spacing: Theme.gap2

        PlayButton {
            visible: part.voice.foundNew
            text: "Hear it"
            what: "the new voice"
            sound: part.audition.loudspeaker.track === part.audition.track ? part.audition.loudspeaker.state : "idle"
            onClicked: part.audition.toggle()
        }

        Button {
            text: "Find another voice"
            busy: part.voice.searching
            onClicked: part.voice.recast()
        }
    }
}
