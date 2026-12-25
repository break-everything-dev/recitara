pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The steps one by one, for those who want to look at each before the next.
Disclosure {
    id: steps

    required property MakeBridge bridge

    signal readingWanted
    signal pastWanted

    label: "One step at a time"

    Repeater {
        model: steps.bridge.steps

        RowLayout {
            id: step

            required property int index
            required property var modelData

            Layout.fillWidth: true
            spacing: Theme.gap4

            Words {
                Layout.alignment: Qt.AlignTop
                text: step.index + 1
                font: Theme.name
                color: Theme.soft
                Accessible.ignored: true
            }

            ColumnLayout {
                spacing: 2

                Words {
                    Layout.fillWidth: true
                    text: step.modelData.label
                    font: Theme.strong
                }

                Words {
                    Layout.fillWidth: true
                    text: step.modelData.status
                    font: Theme.small
                    color: Theme.soft
                }
            }

            Button {
                visible: text !== ""
                size: "small"
                text: step.modelData.action
                busy: steps.bridge.busy === step.modelData.kind
                enabled: steps.bridge.busy === ""
                onClicked: {
                    if (step.modelData.kind === "analyse")
                        steps.readingWanted();
                    else
                        steps.bridge.take(step.modelData.kind);
                }
            }
        }
    }

    Link {
        Layout.topMargin: Theme.gap2
        text: "What was done before"
        onClicked: steps.pastWanted()
    }
}
