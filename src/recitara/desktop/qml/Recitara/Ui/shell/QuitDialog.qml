pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// Quitting would stop work: does the user want that?
Dialog {
    id: dialog

    property var work: []

    signal backgroundChosen
    signal stopChosen

    title: "Recitara is still at work"
    wide: 520

    Repeater {
        model: dialog.work

        Words {
            required property string modelData

            Layout.fillWidth: true
            text: modelData
            font: Theme.strong
        }
    }

    Paragraph {
        Layout.fillWidth: true
        text: "It can go on in the background while the window is closed. If you stop it, everything that is finished is kept, and you can carry on another day."
    }

    answers: [
        Button {
            text: "Cancel"
            look: "quiet"
            onClicked: dialog.close()
        },
        Button {
            text: "Stop and quit"
            onClicked: {
                dialog.close();
                dialog.stopChosen();
            }
        },
        Button {
            text: "Go on in the background"
            look: "solid"
            focus: true
            onClicked: {
                dialog.close();
                dialog.backgroundChosen();
            }
        }
    ]
}
