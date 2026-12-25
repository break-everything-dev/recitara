pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// What this program is, where it keeps things, and whom it has to thank.
ColumnLayout {
    id: group

    required property AboutBridge bridge

    spacing: Theme.gap5

    Problem {
        Layout.fillWidth: true
        visible: group.bridge.missing !== ""
        title: "The program ffmpeg is missing"
        text: "Without it Recitara cannot write audio files. " + group.bridge.missing
    }

    Paragraph {
        Layout.fillWidth: true
        text: "Version " + group.bridge.version + ". Free software under the MIT licence. The name comes from the Latin “recitare”, to read aloud."
    }

    Paragraph {
        Layout.fillWidth: true
        objectName: "independence"
        text: group.bridge.independence
        color: Theme.soft
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.gap2

        Heading {
            Layout.fillWidth: true
            text: "Where your books are"
        }

        Paragraph {
            Layout.fillWidth: true
            text: "Books, recordings and voices are in " + group.bridge.folder
            color: Theme.soft
        }

        Flow {
            Layout.fillWidth: true
            Layout.topMargin: Theme.gap1
            spacing: Theme.gap2

            Button {
                symbol: "folder-open"
                text: "Open the folder"
                onClicked: group.bridge.openFolder()
            }

            Button {
                look: "quiet"
                symbol: "file-text"
                text: "Show the logs"
                tip: "They say why something went wrong"
                onClicked: group.bridge.openLogs()
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.gap2

        Heading {
            Layout.fillWidth: true
            text: "What it is made of"
        }

        Paragraph {
            Layout.fillWidth: true
            text: "Set in Besley, Cabin and Literata, all under the SIL Open Font Licence. Symbols by Lucide, ISC licence. The window is drawn with Qt, under the LGPL. Every speech engine names its own licence under Voices, and every recording lists the sounds it uses."
            color: Theme.soft
        }

        Button {
            Layout.topMargin: Theme.gap1
            text: "Read all licences"
            onClicked: licences.open()
        }
    }

    LicencesDialog {
        id: licences

        bridge: group.bridge
    }
}
