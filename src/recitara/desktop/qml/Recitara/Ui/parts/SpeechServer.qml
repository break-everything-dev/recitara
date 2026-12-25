import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// A speech server of the user's own: where it is, and which of its models speaks.
ColumnLayout {
    id: server

    required property EngineChoice bridge

    spacing: Theme.gap4

    OwnServer {
        Layout.fillWidth: true
        label: "Address of the speech server"
        placeholder: "http://localhost:8880/v1"
        address: server.bridge.serverAddress
        onSaved: address => server.bridge.saveServer(address)
    }

    TextField {
        id: model

        Layout.fillWidth: true
        label: "Model of the speech server"
        placeholder: "tts-1"
        hint: server.bridge.aboutServerModel
        editor.inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
        onSettled: text => server.bridge.saveServerModel(text)

        FieldValue {
            into: model
            value: server.bridge.serverModel
        }
    }
}
