import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Beside the big button: hear one chapter before the whole book, take only some, or record all of
// it once more.
ColumnLayout {
    id: partly

    required property PartlyBridge bridge
    // Which of them waits for an answer; see MakeBridge.busy.
    required property string busy

    signal chaptersWanted
    signal againWanted

    readonly property bool any: bridge.several || bridge.beforeStartingOver !== ""

    visible: any
    spacing: Theme.gap2

    Flow {
        Layout.fillWidth: true
        spacing: Theme.gap2

        Button {
            visible: partly.bridge.trialPossible
            size: "small"
            text: "Try the first chapter"
            busy: partly.busy === "first"
            onClicked: partly.bridge.tryFirst()
        }

        Button {
            visible: partly.bridge.several
            size: "small"
            text: "Choose chapters…"
            busy: partly.busy === "some"
            onClicked: partly.chaptersWanted()
        }

        Button {
            visible: partly.bridge.beforeStartingOver !== ""
            size: "small"
            text: "Record it all again…"
            busy: partly.busy === "over"
            onClicked: partly.againWanted()
        }
    }

    Words {
        Layout.fillWidth: true
        visible: partly.bridge.trialPossible
        text: "One chapter lets you hear the voices before the whole book is recorded."
        font: Theme.small
        color: Theme.soft
    }
}
