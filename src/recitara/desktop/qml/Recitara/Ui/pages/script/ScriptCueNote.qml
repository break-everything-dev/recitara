import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// A sound at certain words of the text.
ScriptNoteFrame {
    id: note

    required property ScriptBridge bridge
    required property Navigation navigation
    required property Loudspeaker loudspeaker

    readonly property ScriptSounds sounds: bridge.sounds
    readonly property var cue: sounds.cue

    label: "Change this sound"

    Words {
        Layout.fillWidth: true
        text: "“" + (note.cue.quote ?? "") + "”"
        font.family: Theme.bookFamily
        font.pixelSize: Theme.sized(17)
        font.italic: true
        lineHeight: 1.1
    }

    Words {
        Layout.fillWidth: true
        visible: text !== ""
        text: note.cue.reason ?? ""
    }

    BasisLabel {
        Layout.topMargin: -Theme.gap2
        basis: note.cue.basis ?? "default"
    }

    SoundField {
        Layout.fillWidth: true
        sounds: note.sounds
        loudspeaker: note.loudspeaker
        label: "What can be heard"
        value: note.cue.sound ?? ""
        action: "Use this sound"
        onUsed: sound => note.sounds.setSound(sound)
    }

    LevelField {
        Layout.fillWidth: true
        sounds: note.sounds
        amount: note.cue
        onChosen: level => note.sounds.setLevel(level)
    }

    Button {
        size: "small"
        symbol: "trash"
        text: "Remove this sound"
        onClicked: note.sounds.removeSound()
    }

    SoundRules {
        Layout.fillWidth: true
        silent: note.sounds.silent
        onMakeWanted: note.navigation.openSection("make")
    }
}
