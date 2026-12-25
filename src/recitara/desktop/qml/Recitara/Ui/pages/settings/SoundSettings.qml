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

                FieldValue {
                    into: field
                    value: group.bridge.soundFolder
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

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.gap2

            Heading {
                Layout.fillWidth: true
                text: "Where the recordings come from"
            }

            Paragraph {
                Layout.fillWidth: true
                text: "They are fetched when a book needs them, and nobody is contacted before. Most are downloaded from huggingface.co, which keeps a copy of the FSD50K collection. They were first published at freesound.org, and the page there states the licence of each. A few are downloaded from upload.wikimedia.org; their pages are at commons.wikimedia.org. Whoever runs these servers learns the internet address of your connection and which file is wanted, but nothing about your book."
                color: Theme.soft
            }

            Paragraph {
                Layout.fillWidth: true
                text: "Every recording is checked before it is used, and kept. The file “credits.txt” beside a finished audiobook names the page and the server of each sound."
                color: Theme.soft
            }
        }

        FolderDialog {
            id: chooser

            title: "Folder with your own sounds"
            onAccepted: group.bridge.saveSoundFolder(selectedFolder.toString())
        }
    }
}
