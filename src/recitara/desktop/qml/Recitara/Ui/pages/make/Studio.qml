import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// While a book is being made: the line that is spoken right now, and how far we are.
ColumnLayout {
    id: room

    required property StudioBridge bridge

    signal answerWanted

    spacing: Theme.gap6

    Item {
        Layout.fillWidth: true
        implicitHeight: Theme.sized(290)
        visible: room.bridge.recording
        clip: true

        ColumnLayout {
            width: parent.width
            spacing: Theme.gap4

            Row {
                Layout.fillWidth: true

                Words {
                    text: room.bridge.line.speaker
                    font.family: Theme.uiFamily
                    font.pixelSize: Theme.textL
                    font.weight: Font.Bold
                    color: room.bridge.line.hue < 0 ? Theme.soft : Theme.voiceInk(room.bridge.line.hue)
                    wrapMode: Text.NoWrap
                }

                Words {
                    visible: text !== ""
                    text: room.bridge.line.how === "" ? "" : ", " + room.bridge.line.how
                    font: Theme.large
                    color: Theme.soft
                    wrapMode: Text.NoWrap
                }
            }

            SpokenLine {
                Layout.fillWidth: true
                text: room.bridge.line.words
                hue: room.bridge.line.hue
                size: Theme.sized(room.width < 560 ? 23 : 28)
            }
        }

        // A long line fades out instead of being cut off.
        Rectangle {
            anchors.bottom: parent.bottom
            width: parent.width
            height: 52

            gradient: Gradient {
                GradientStop {
                    position: 0
                    color: Qt.alpha(Theme.page, 0)
                }
                GradientStop {
                    position: 1
                    color: Theme.page
                }
            }
        }
    }

    JobStatus {
        Layout.fillWidth: true
        work: room.bridge.title
        detail: [room.bridge.step, room.bridge.detail].filter(part => part !== "").join(". ")
        timeLeft: room.bridge.progress
        share: room.bridge.share
        unknown: room.bridge.unsized
        stopping: room.bridge.stopping
        onStopped: room.bridge.stop()
    }

    Button {
        visible: room.bridge.asks
        look: "solid"
        text: "Answer the question"
        onClicked: room.answerWanted()
    }
}
