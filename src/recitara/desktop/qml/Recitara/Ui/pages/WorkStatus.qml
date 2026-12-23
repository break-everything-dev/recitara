import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The work that is going on: what is done, how far it is, how long it will take, and a way to
// stop it.
ColumnLayout {
    id: status

    required property StudioBridge studio

    signal answerWanted

    spacing: Theme.gap2

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.gap4

        Words {
            Layout.fillWidth: true
            text: status.studio.title
            font: Theme.largeStrong
        }

        Words {
            text: status.studio.progress
            color: Theme.soft
            wrapMode: Text.NoWrap
            font: Theme.numbers
        }
    }

    Progress {
        Layout.fillWidth: true
        label: status.studio.title
        value: status.studio.share
        unknown: status.studio.unsized
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.gap4

        Words {
            Layout.fillWidth: true
            text: [status.studio.step, status.studio.detail].filter(part => part !== "").join(". ")
            color: Theme.soft
        }

        Button {
            visible: status.studio.asks
            look: "solid"
            size: "small"
            text: "Answer the question"
            onClicked: status.answerWanted()
        }

        Button {
            size: "small"
            symbol: "square"
            text: status.studio.stopping ? "Stopping…" : "Stop"
            busy: status.studio.stopping
            onClicked: status.studio.stop()
        }
    }
}
