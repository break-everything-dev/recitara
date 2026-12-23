pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// A note at one line: who says it, how, and why we think so.
ScriptNoteFrame {
    id: sheet

    required property ScriptBridge bridge
    required property Navigation navigation
    required property Loudspeaker loudspeaker

    readonly property var line: bridge.note.line
    property alias speaker: speaker

    label: "Change this line"

    head: PlayButton {
        text: "Hear it"
        what: "this line"
        sound: sheet.loudspeaker.track === sheet.bridge.lineTrack ? sheet.loudspeaker.state : "idle"
        onClicked: sheet.bridge.hear(sheet.line.id)
    }

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: doubt.implicitHeight + 2 * Theme.gap3
        visible: sheet.line.unsure === true
        color: Theme.waitTint

        Rectangle {
            width: 4
            height: parent.height
            color: Theme.wait
        }

        GridLayout {
            id: doubt

            x: Theme.gap3 + 4
            y: Theme.gap3
            width: parent.width - x - Theme.gap3
            columns: sheet.docked ? 2 : 1
            columnSpacing: Theme.gap3
            rowSpacing: Theme.gap2

            Words {
                Layout.fillWidth: true
                text: "The reading was not sure who says this."
            }

            Button {
                Layout.maximumWidth: parent.width
                size: "small"
                look: "solid"
                text: sheet.line.yes ?? ""
                onClicked: sheet.bridge.confirm()
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.gap1

        Select {
            id: speaker

            Layout.fillWidth: true
            label: "Who speaks"
            options: sheet.line.speakers ?? []
            value: sheet.line.speaker
            onPicked: value => sheet.bridge.note.setSpeaker(value)
        }

        BasisLabel {
            basis: sheet.line.speakerBasis ?? "default"
        }

        Link {
            Layout.maximumWidth: parent.width
            visible: sheet.line.name !== ""
            text: "Open the voice of " + (sheet.line.name ?? "")
            font: Theme.small
            onClicked: sheet.navigation.openPart("cast", sheet.line.speaker)
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.gap2

        Select {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            label: "Mood"
            options: sheet.bridge.note.emotions
            value: sheet.line.emotion
            onPicked: value => sheet.bridge.note.direct("emotion", value)
        }

        Select {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            label: "Loudness"
            options: sheet.bridge.note.loudnesses
            value: sheet.line.loudness
            onPicked: value => sheet.bridge.note.direct("loudness", value)
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        Layout.topMargin: -Theme.gap2
        visible: sheet.line.basis !== undefined && sheet.line.basis !== "default"
        spacing: Theme.gap1

        BasisLabel {
            basis: sheet.line.basis ?? "default"
        }

        Evidence {
            Layout.fillWidth: true
            visible: quotes.length > 0
            basis: sheet.line.basis ?? "default"
            quotes: sheet.line.quotes ?? []
            linked: true
            onOpened: quote => sheet.navigation.openTextAt(quote.chapter, quote.start)
        }
    }

    ScriptLineNuances {
        Layout.fillWidth: true
        writing: sheet.bridge.note
    }

    ScriptLineSounds {
        Layout.fillWidth: true
        bridge: sheet.bridge
    }
}
