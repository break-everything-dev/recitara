import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Words of one's own, said by one speech engine: to hear it, to see how quick it is on this
// computer, and to keep the recording. Ctrl+Enter speaks.
Dialog {
    id: dialog

    required property EngineTrial trial

    title: "Try " + trial.name
    wide: 560
    onClosed: if (trial.loudspeaker.track === trial.track)
        trial.loudspeaker.stop()

    TextArea {
        id: words

        Layout.fillWidth: true
        label: "Words to speak"
        hint: dialog.trial.note
        error: dialog.trial.problem
        minimumLines: 3
        maximumLines: 8
        onEdited: text => dialog.trial.setWords(text)
        Keys.onPressed: event => {
            const enter = event.key === Qt.Key_Return || event.key === Qt.Key_Enter;
            if (enter && event.modifiers & Qt.ControlModifier) {
                dialog.trial.toggle();
                event.accepted = true;
            }
        }

        FieldValue {
            into: words
            value: dialog.trial.words
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.gap4

        PlayButton {
            what: dialog.trial.name
            text: "Say it"
            sound: dialog.trial.loudspeaker.track === dialog.trial.track ? dialog.trial.loudspeaker.state : "idle"
            onClicked: dialog.trial.toggle()
        }

        Words {
            Layout.fillWidth: true
            text: dialog.trial.speed !== "" ? dialog.trial.speed : "Then you see how quick it is on this computer."
            color: Theme.soft
        }
    }

    FileDialog {
        id: saving

        title: "Save this recording"
        fileMode: FileDialog.SaveFile
        nameFilters: ["Recordings (*.wav)"]
        onAccepted: dialog.trial.save(selectedFile)
    }

    answers: [
        Button {
            symbol: "save"
            text: "Save as…"
            enabled: dialog.trial.spoken && !busy
            busy: dialog.trial.busy === "save"
            onClicked: {
                saving.selectedFile = dialog.trial.suggested;
                saving.open();
            }
        },
        Button {
            text: "Close"
            look: "solid"
            onClicked: dialog.close()
        }
    ]
}
