import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// Work that is going on: what it does, how far it is, how long it will take, and a way to stop
// it. The words come from model/job_progress.py.
ColumnLayout {
    id: status

    required property string work
    // What is being worked on right now, e.g. "Chapter 3: who is speaking".
    property string detail: ""
    property string timeLeft: ""
    property real share: 0
    property bool unknown: false
    // It has not begun: there is no progress to show.
    property bool waiting: false
    // Somebody has pressed Stop, and the work has not come to its end yet.
    property bool stopping: false

    signal stopped

    spacing: Theme.gap2

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.gap4

        Words {
            Layout.fillWidth: true
            text: status.work
            font: Theme.strong
        }

        Words {
            text: status.timeLeft
            color: Theme.soft
            wrapMode: Text.NoWrap
            font.features: {
                "tnum": 1
            }
        }
    }

    Progress {
        Layout.fillWidth: true
        visible: !status.waiting
        label: status.work
        value: status.share
        unknown: status.unknown
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.gap4

        Words {
            Layout.fillWidth: true
            text: status.detail
            font: Theme.small
            color: Theme.soft
            maximumLineCount: 2
            elide: Text.ElideRight
        }

        Button {
            size: "small"
            symbol: "square"
            text: status.stopping ? "Stopping…" : "Stop"
            busy: status.stopping
            onClicked: status.stopped()
        }
    }
}
