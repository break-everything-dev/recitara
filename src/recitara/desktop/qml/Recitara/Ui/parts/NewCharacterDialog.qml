import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Somebody whom the reading missed: a name, and what anybody can say about their voice.
Dialog {
    id: dialog

    required property NewcomerBridge bridge

    // The line they say, if they were missed there.
    property string line: ""
    property string words: ""
    property string voice: ""
    // The answer may come after the form was closed and opened for somebody else.
    property bool sent: false

    readonly property int years: age.text.trim() === "" ? 0 : parseInt(age.text)
    readonly property bool complete: name.text.trim() !== "" && voice !== "" && age.error === ""

    function save() {
        if (!complete || bridge.busy)
            return;
        sent = true;
        bridge.add(name.text, voice, years, line);
    }

    title: "Somebody new"
    wide: 480

    Connections {
        target: dialog.bridge

        function onWanted(line: string, words: string) {
            dialog.line = line;
            dialog.words = words;
            dialog.voice = "";
            dialog.sent = false;
            name.text = "";
            age.text = "";
            dialog.open();
            name.forceActiveFocus(Qt.TabFocusReason);
        }

        function onJoined() {
            if (dialog.sent)
                dialog.close();
        }
    }

    Words {
        Layout.fillWidth: true
        visible: dialog.words !== ""
        text: dialog.words
        font: Theme.bookSmall
        color: Theme.soft
        maximumLineCount: 2
        elide: Text.ElideRight
    }

    TextField {
        id: name

        Layout.fillWidth: true
        label: "Name"
        hint: "What the book calls them."
        editor.maximumLength: 120
        onAccepted: dialog.save()
    }

    Choice {
        Layout.fillWidth: true
        label: "Voice"
        options: dialog.bridge.voices
        value: dialog.voice
        onPicked: value => dialog.voice = value
    }

    TextField {
        id: age

        Layout.fillWidth: true
        label: "Age"
        hint: "In years, roughly. Leave it empty if you do not know."
        error: text.trim() === "" || (/^\s*\d+\s*$/.test(text) && parseInt(text) >= 1 && parseInt(text) <= 120) ? "" : "A number from 1 to 120, or nothing."
        editor.inputMethodHints: Qt.ImhDigitsOnly
        onAccepted: dialog.save()
    }

    Paragraph {
        Layout.fillWidth: true
        text: "The rest of the voice is worked out from this. You can change all of it on the Cast page."
        color: Theme.soft
    }

    Problem {
        Layout.fillWidth: true
        visible: dialog.bridge.problem !== ""
        title: "Nobody was added"
        text: dialog.bridge.problem
    }

    answers: [
        Button {
            text: "Cancel"
            look: "quiet"
            onClicked: dialog.close()
        },
        Button {
            text: dialog.line !== "" ? "Add, and give them the line" : "Add to the cast"
            look: "solid"
            busy: dialog.bridge.busy
            enabled: dialog.complete && !busy
            onClicked: dialog.save()
        }
    ]
}
