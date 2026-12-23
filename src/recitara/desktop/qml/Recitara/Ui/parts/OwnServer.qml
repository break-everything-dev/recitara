import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// The address of a server of the user's own. It is saved with a button or Enter, never while it
// is still being typed, because what follows is asked of that address.
GridLayout {
    id: server

    required property string label
    property string address: ""
    property string placeholder: ""
    // Why it did not answer.
    property string problem: ""

    signal saved(string address)

    readonly property string wanted: field.text.trim()

    onAddressChanged: field.text = address
    Component.onCompleted: field.text = address

    columns: width < 420 ? 1 : 2
    columnSpacing: Theme.gap2
    rowSpacing: Theme.gap2

    TextField {
        id: field

        Layout.fillWidth: true
        label: server.label
        placeholder: server.placeholder
        hint: "With /v1 at the end, if the server uses it. Kept for all books."
        error: server.wanted === server.address ? server.problem : ""
        editor.inputMethodHints: Qt.ImhUrlCharactersOnly | Qt.ImhNoAutoUppercase
        onAccepted: if (server.wanted !== server.address)
            server.saved(server.wanted)
    }

    Button {
        Layout.alignment: Qt.AlignTop
        // Level with the field, below its name.
        Layout.topMargin: server.columns > 1 ? field.editor.mapToItem(field, 0, 0).y : 0
        text: "Save address"
        enabled: server.wanted !== server.address
        onClicked: server.saved(server.wanted)
    }
}
