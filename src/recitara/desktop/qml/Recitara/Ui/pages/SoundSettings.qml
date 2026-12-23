pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Where background sounds come from.
Loaded {
    id: group

    required property DefaultsBridge bridge

    of: bridge
    what: "your settings"

    ColumnLayout {
        spacing: Theme.gap5

        GridLayout {
            Layout.fillWidth: true
            columns: width < 460 ? 1 : 2
            columnSpacing: Theme.gap2
            rowSpacing: Theme.gap2

            TextField {
                id: field

                Layout.fillWidth: true
                label: "Folder with your own sounds"
                hint: "Searched first. Name the files after what they are, such as “church bells.wav”."
                placeholder: "None"
                editor.inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                onSettled: text => group.bridge.saveSoundFolder(text)

                // Typing breaks a binding, and a refused change has to come back.
                Binding {
                    field.text: group.bridge.soundFolder
                }
            }

            Row {
                Layout.alignment: Qt.AlignTop
                Layout.topMargin: parent.columns > 1 ? field.editor.y : 0
                spacing: Theme.gap2

                Button {
                    symbol: "folder-open"
                    text: "Choose…"
                    Accessible.name: "Choose the folder with your own sounds"
                    onClicked: chooser.open()
                }

                Button {
                    visible: group.bridge.soundFolder !== ""
                    look: "quiet"
                    text: "None"
                    Accessible.name: "Use no folder of your own"
                    onClicked: group.bridge.saveSoundFolder("")
                }
            }
        }

        Switch {
            Layout.fillWidth: true
            label: "Fetch sounds from the internet"
            hint: "Only recordings that are free of copyright. Switched off, Recitara makes its own."
            on: group.bridge.fetchSounds
            onToggled: on => group.bridge.setFetchSounds(on)
        }

        FolderDialog {
            id: chooser

            title: "Folder with your own sounds"
            onAccepted: group.bridge.saveSoundFolder(selectedFolder.toString())
        }
    }
}
