import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// How the last work on the book ended, and why something did not start.
ColumnLayout {
    id: news

    required property MakeBridge bridge

    readonly property bool failed: bridge.failure !== ""
    readonly property bool stopped: bridge.stopped.title !== undefined
    readonly property bool any: failed || stopped || bridge.outcome.length > 0

    visible: any
    spacing: Theme.gap4

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: said.implicitHeight + 2 * Theme.gap4
        visible: news.bridge.outcome.length > 0
        color: news.bridge.outcome.length > 1 ? Theme.waitTint : Theme.goTint
        Accessible.role: Accessible.AlertMessage
        Accessible.name: Array.from(news.bridge.outcome).join(" ")

        Rectangle {
            width: 4
            height: parent.height
            color: news.bridge.outcome.length > 1 ? Theme.wait : Theme.go
        }

        ColumnLayout {
            id: said

            x: Theme.gap4 + 4
            y: Theme.gap4
            width: parent.width - 2 * Theme.gap4 - 4
            spacing: Theme.gap2

            Repeater {
                model: news.bridge.outcome

                Paragraph {
                    required property string modelData

                    Layout.fillWidth: true
                    text: modelData
                    Accessible.ignored: true
                }
            }
        }
    }

    Problem {
        Layout.fillWidth: true
        visible: news.stopped
        title: news.bridge.stopped.title ?? ""
        text: news.bridge.stopped.text ?? ""
    }

    Problem {
        Layout.fillWidth: true
        visible: news.failed
        title: "It did not start"
        text: news.bridge.failure
    }
}
