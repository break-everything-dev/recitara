import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// Asks before something that is hard to take back. `yes` says what will happen, never "OK".
Dialog {
    id: dialog

    property string text: ""
    property string yes: ""
    property string no: "Cancel"

    signal agreed

    wide: 480

    Paragraph {
        Layout.fillWidth: true
        text: dialog.text
    }

    answers: [
        Button {
            text: dialog.no
            look: "quiet"
            onClicked: dialog.close()
        },
        Button {
            text: dialog.yes
            look: "solid"
            onClicked: {
                dialog.close();
                dialog.agreed();
            }
        }
    ]
}
