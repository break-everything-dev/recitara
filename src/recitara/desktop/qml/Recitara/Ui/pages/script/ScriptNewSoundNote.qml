import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Puts a sound where there was none.
ScriptNoteFrame {
    id: note

    required property ScriptBridge bridge
    required property Navigation navigation
    required property Loudspeaker loudspeaker

    readonly property ScriptSounds sounds: bridge.sounds
    readonly property var place: sounds.place
    readonly property bool marked: (place.quote ?? "") !== ""

    label: "Add a sound here"
    Component.onCompleted: Qt.callLater(field.take)

    Words {
        Layout.fillWidth: true
        visible: note.marked
        text: "“" + (note.place.quote ?? "") + "”"
        font.family: Theme.bookFamily
        font.pixelSize: Theme.sized(17)
        font.italic: true
        lineHeight: 1.1
    }

    WordPicker {
        id: picker

        Layout.fillWidth: true
        visible: !note.marked
        words: note.place.words ?? []
    }

    SoundField {
        id: field

        Layout.fillWidth: true
        sounds: note.sounds
        loudspeaker: note.loudspeaker
        label: "What can be heard"
        action: "Add this sound"
        busy: note.sounds.adding
        onUsed: sound => {
            if (note.marked)
                note.sounds.addSound(sound, note.place.start, note.place.end);
            else
                note.sounds.addSound(sound, picker.start, picker.end);
        }
    }

    Words {
        Layout.fillWidth: true
        text: "Say it in plain words, such as “owl at night” or “heavy door closing”. It is heard when the reader comes to the words above."
        font: Theme.small
        lineHeight: 1.1
        color: Theme.soft
    }
}
