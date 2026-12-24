pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Where a word stands, why it is said like this, and how it should be said instead.
ColumnLayout {
    id: form

    required property UnusualWordsBridge bridge
    required property string word
    // What is known about a word of the list; empty for one that is not on it yet.
    property var details: ({})
    // What to say about one that is not.
    property string lead: ""

    readonly property string typed: details.typed ?? ""
    // Empty as long as nothing else was written: the word as it is said now.
    readonly property string other: spoken.text.trim() === typed ? "" : spoken.text.trim()

    function _state(inSentence: bool): string {
        const speaker = bridge.loudspeaker;
        return speaker.track === bridge.track(word, other, inSentence) ? speaker.state : "idle";
    }

    function _keep() {
        if (other !== "")
            bridge.say(word, other);
    }

    onWordChanged: spoken.text = typed
    onTypedChanged: spoken.text = typed
    Component.onCompleted: spoken.text = typed

    spacing: Theme.gap3

    Paragraph {
        Layout.fillWidth: true
        visible: text !== ""
        text: form.lead
    }

    Paragraph {
        Layout.fillWidth: true
        visible: text !== ""
        text: form.details.sentence ?? ""
        font: Theme.bookSmall
    }

    Words {
        Layout.fillWidth: true
        visible: text !== ""
        text: form.details.about ?? ""
        font: Theme.small
        color: Theme.soft
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.gap3

        TextField {
            id: spoken

            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            label: "Sounds like"
            placeholder: "her-MY-uh-nee"
            hint: "In syllables, the stressed one in capitals; or any spelling that sounds right."
            onAccepted: form._keep()
        }

        Button {
            Layout.alignment: Qt.AlignTop
            Layout.topMargin: Theme.sized(24)
            look: "solid"
            text: "Keep"
            busy: form.bridge.busy === form.word
            enabled: !busy && form.other !== ""
            onClicked: form._keep()
        }
    }

    RowLayout {
        spacing: Theme.gap3

        PlayButton {
            size: "small"
            text: "In its sentence"
            what: form.word
            visible: (form.details.sentence ?? "") !== ""
            sound: form._state(true)
            onClicked: form.bridge.hear(form.word, form.other, true)
        }

        PlayButton {
            size: "small"
            text: "Alone"
            what: form.word
            sound: form._state(false)
            onClicked: form.bridge.hear(form.word, form.other, false)
        }

        Button {
            visible: form.details.chosen ?? false
            size: "small"
            look: "quiet"
            text: "Forget my choice"
            onClicked: form.bridge.say(form.word, "")
        }
    }
}
