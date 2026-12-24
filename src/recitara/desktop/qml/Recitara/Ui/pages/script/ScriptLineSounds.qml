pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// What is heard around a line: the scene it belongs to and the sounds it mentions.
ColumnLayout {
    id: around

    required property ScriptBridge bridge

    readonly property var line: bridge.note.line

    spacing: Theme.gap2

    component Around: RowLayout {
        id: row

        property string symbol
        property alias text: link.text

        signal clicked

        Layout.fillWidth: true
        spacing: Theme.gap2

        Icon {
            Layout.alignment: Qt.AlignTop
            Layout.topMargin: 2
            name: row.symbol
            size: 16
            color: Theme.soft
        }

        Link {
            id: link

            Layout.fillWidth: true
            onClicked: row.clicked()
        }
    }

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 1
        color: Theme.hair
    }

    Heading {
        Layout.topMargin: Theme.gap2
        level: 3
        text: "Heard around it"
        font: Theme.strong
    }

    Around {
        visible: around.line.scene?.id !== undefined
        symbol: "trees"
        text: around.line.scene?.words ?? ""
        onClicked: around.bridge.openNote("scene", around.line.scene.id)
    }

    Repeater {
        model: around.line.sounds ?? []

        Around {
            required property var modelData

            symbol: "audio-waveform"
            text: modelData.words
            onClicked: around.bridge.openNote("cue", modelData.id)
        }
    }

    Button {
        Layout.topMargin: Theme.gap1
        size: "small"
        symbol: "plus"
        text: "Add a sound here"
        onClicked: around.bridge.newSound()
    }
}
