pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// What the comparison with the text found, line by line, and what you can do about it.
ColumnLayout {
    id: checks

    required property ChecksBridge bridge
    property bool titled: true

    spacing: Theme.gap3

    Heading {
        Layout.fillWidth: true
        visible: checks.titled
        text: "Compared with the book"
    }

    Paragraph {
        Layout.fillWidth: true
        text: checks.bridge.summary
        color: Theme.soft
    }

    Repeater {
        model: checks.bridge.remarks

        Paragraph {
            required property string modelData

            Layout.fillWidth: true
            text: modelData
            color: Theme.soft
        }
    }

    Repeater {
        model: checks.bridge.findings

        Finding {
            Layout.fillWidth: true
            bridge: checks.bridge
        }
    }

    Button {
        Layout.topMargin: Theme.gap2
        size: "small"
        symbol: "mic"
        text: "Record this chapter again"
        busy: checks.bridge.busy === "chapter"
        enabled: checks.bridge.canRecord
        onClicked: sure.open()
    }

    Words {
        Layout.fillWidth: true
        text: "Speaks every line afresh. If you change a line in the script, only that line is recorded."
        font: Theme.small
        color: Theme.soft
    }

    ConfirmDialog {
        id: sure

        title: "Record this chapter again?"
        text: "Every line is spoken afresh, also those that sound right now, and the recording there is will be replaced. You can go on listening meanwhile."
        yes: "Record it again"
        no: "Keep it"
        onAgreed: checks.bridge.recordChapter()
    }
}
