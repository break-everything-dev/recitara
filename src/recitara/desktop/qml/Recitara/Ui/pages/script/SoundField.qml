import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// A sound in plain words. You can hear what they lead to before you decide.
ColumnLayout {
    id: field

    required property ScriptSounds sounds
    required property Loudspeaker loudspeaker
    required property string label
    // The sound as it is now, or empty for a new one.
    property string value: ""
    // Behind a scene, and not at certain words.
    property bool bed: false
    // What the button does that takes the sound over.
    required property string action
    property bool busy: false
    // The note it is in. What was typed into one says nothing about the next.
    readonly property string subject: sounds.note

    signal used(string sound)

    readonly property string words: input.text.trim()
    readonly property string found: sounds.found[words] ?? ""

    // Whoever adds a sound types next; typed over the text, letters are shortcuts.
    function take() {
        input.forceActiveFocus(Qt.OtherFocusReason);
    }

    function _use() {
        if (words.length > 1 && words !== value && !busy)
            used(words);
    }

    spacing: Theme.gap2
    onValueChanged: input.text = value
    onSubjectChanged: input.text = value

    TextField {
        id: input

        Layout.fillWidth: true
        label: field.label
        placeholder: field.bed ? "rain on a window" : "door creaking"
        editor.maximumLength: 200
        onAccepted: field._use()
        Component.onCompleted: text = field.value
    }

    Flow {
        Layout.fillWidth: true
        spacing: Theme.gap2

        PlayButton {
            text: "Hear it"
            what: field.words === "" ? "the sound" : field.words
            enabled: field.words.length > 1
            sound: field.loudspeaker.track === "sound " + field.words ? field.loudspeaker.state : "idle"
            onClicked: field.sounds.hear(field.words, field.bed)
        }

        Button {
            height: Theme.control
            visible: field.words !== field.value
            size: "small"
            look: "solid"
            text: field.action
            busy: field.busy
            enabled: !busy && field.words.length > 1
            onClicked: field._use()
        }
    }

    Words {
        Layout.fillWidth: true
        visible: text !== ""
        text: field.found || field.sounds.mayFetch
        font: Theme.small
        color: Theme.soft
    }
}
