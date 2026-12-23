import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// A line that needs an ear: whose it is, what it should say, what was heard instead.
Rectangle {
    id: finding

    required property ChecksBridge bridge

    // One row of ChecksBridge.findings.
    required property string found
    required property string speaker
    required property string clock
    required property string words
    required property string problem
    required property string line

    implicitHeight: column.implicitHeight + 2 * Theme.gap4
    color: Theme.page
    Accessible.role: Accessible.Grouping
    Accessible.name: speaker + ", " + clock + ". " + problem

    Rectangle {
        width: 4
        height: parent.height
        color: Theme.wait
    }

    ColumnLayout {
        id: column

        x: Theme.gap4 + 4
        y: Theme.gap4
        width: parent.width - 2 * Theme.gap4 - 4
        spacing: Theme.gap2

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.gap3

            Words {
                Layout.fillWidth: true
                text: finding.speaker
                font: Theme.strong
            }

            Words {
                text: finding.clock
                font: Theme.numbers
                color: Theme.soft
            }
        }

        Words {
            Layout.fillWidth: true
            text: finding.words
            font: Theme.bookSmall
            lineHeight: Theme.bookLine
            maximumLineCount: 4
            elide: Text.ElideRight
        }

        Paragraph {
            Layout.fillWidth: true
            text: finding.problem
        }

        Flow {
            Layout.fillWidth: true
            Layout.topMargin: Theme.gap1
            spacing: Theme.gap2

            Button {
                look: "go"
                size: "small"
                text: "Hear it"
                onClicked: finding.bridge.hear(finding.found)
            }

            Button {
                size: "small"
                symbol: "check"
                text: "Sounds fine"
                onClicked: finding.bridge.accept(finding.found)
            }

            Button {
                visible: finding.line !== ""
                size: "small"
                text: "Record it again"
                busy: finding.bridge.busy === "line " + finding.line
                enabled: finding.bridge.canRecord
                onClicked: finding.bridge.recordLine(finding.line)
            }

            Item {
                visible: finding.line !== ""
                implicitWidth: change.implicitWidth
                implicitHeight: Theme.controlSmall

                Link {
                    id: change

                    anchors.verticalCenter: parent.verticalCenter
                    text: "Change how it is said"
                    font: Theme.small
                    onClicked: finding.bridge.openLine(finding.line)
                }
            }
        }
    }
}
