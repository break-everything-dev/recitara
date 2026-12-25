import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// One key: it goes in, and does not come out.
ColumnLayout {
    id: row

    required property string key
    required property string name
    required property bool saved
    required property string use
    required property string page

    required property DefaultsBridge bridge

    signal forgotten

    readonly property bool hasPlace: bridge.keyStore !== "" || bridge.keysInFile

    function save() {
        if (field.text.trim() !== "" && hasPlace)
            bridge.saveKey(key, field.text);
    }

    spacing: Theme.gap2

    GridLayout {
        Layout.fillWidth: true
        columns: width < 460 ? 1 : 2
        columnSpacing: Theme.gap2
        rowSpacing: Theme.gap2

        TextField {
            id: field

            Layout.fillWidth: true
            label: row.name
            hint: row.use
            secret: true
            placeholder: row.saved ? "Saved. Type to replace it" : "Not set"
            editor.inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
            onAccepted: row.save()
        }

        Row {
            Layout.alignment: Qt.AlignTop
            Layout.topMargin: parent.columns > 1 ? field.editor.y : 0
            spacing: Theme.gap2

            Button {
                text: "Save key"
                enabled: field.text.trim() !== "" && row.hasPlace
                Accessible.name: "Save key for " + row.name
                onClicked: row.save()
            }

            Button {
                visible: row.saved
                look: "quiet"
                text: "Forget…"
                Accessible.name: "Forget the key for " + row.name
                onClicked: row.forgotten()
            }

            Button {
                visible: !row.saved && row.page !== ""
                look: "quiet"
                symbol: "external-link"
                text: "Get a key"
                tip: row.page
                Accessible.name: "Get a key for " + row.name
                onClicked: Qt.openUrlExternally(row.page)
            }
        }
    }

    Connections {
        target: row.bridge

        function onKeySaved(key: string) {
            if (key === row.key)
                field.text = "";
        }
    }
}
