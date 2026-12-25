pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Where a scene takes place, and what can be heard behind the voices all the while.
ScriptNoteFrame {
    id: note

    required property ScriptBridge bridge
    required property Navigation navigation
    required property Loudspeaker loudspeaker

    readonly property ScriptSounds sounds: bridge.sounds
    readonly property var scene: sounds.scene
    readonly property int beds: scene.beds?.length ?? 0
    property bool adding: false

    label: "Change this scene"
    // The field for the next sound goes away once that is in the list.
    onBedsChanged: adding = false

    Connections {
        target: note.sounds

        function onNoteChanged() {
            note.adding = false;
        }
    }

    TextField {
        id: setting

        Layout.fillWidth: true
        label: "Where it takes place"
        hint: "Only for you. What can be heard is chosen below."
        onSettled: text => note.sounds.setSetting(text)

        FieldValue {
            into: setting
            value: note.scene.setting ?? ""
        }
    }

    Select {
        Layout.fillWidth: true
        label: "The voices sound as if in"
        options: note.sounds.rooms
        value: note.scene.room
        onPicked: value => note.sounds.setRoom(value)
    }

    Repeater {
        // By number: a change of one sound must not make all fields anew.
        model: note.beds

        ColumnLayout {
            id: behind

            required property int index
            readonly property var sound: note.scene.beds[index] ?? {}

            Layout.fillWidth: true
            spacing: Theme.gap3

            SoundField {
                Layout.fillWidth: true
                sounds: note.sounds
                loudspeaker: note.loudspeaker
                bed: true
                label: behind.sound.label ?? ""
                value: behind.sound.sound ?? ""
                action: "Use this sound"
                onUsed: sound => note.sounds.setBed(behind.index, sound)
            }

            LevelField {
                Layout.fillWidth: true
                sounds: note.sounds
                amount: behind.sound
                onChosen: level => note.sounds.setBedLevel(behind.index, level)
            }

            Words {
                Layout.fillWidth: true
                visible: text !== ""
                text: behind.sound.reason ?? ""
                font: Theme.small
                color: Theme.soft
            }

            BasisLabel {
                Layout.topMargin: -Theme.gap2
                basis: behind.sound.basis ?? "default"
            }

            Button {
                Layout.leftMargin: -10
                size: "small"
                look: "quiet"
                symbol: "trash"
                text: "Remove this sound"
                onClicked: note.sounds.removeBed(behind.index)
            }

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 1
                color: Theme.hair
            }
        }
    }

    Loader {
        Layout.fillWidth: true
        active: note.adding || note.beds === 0
        visible: active
        sourceComponent: SoundField {
            sounds: note.sounds
            loudspeaker: note.loudspeaker
            bed: true
            label: note.beds === 0 ? "Background sound, none so far" : "Another background sound"
            action: "Add this sound"
            onUsed: sound => note.sounds.addBed(sound)
        }
    }

    Button {
        visible: !note.adding && note.beds > 0
        size: "small"
        symbol: "plus"
        text: "Add a background sound"
        onClicked: note.adding = true
    }

    SoundRules {
        Layout.fillWidth: true
        silent: note.sounds.silent
        onMakeWanted: note.navigation.openSection("make")
    }
}
