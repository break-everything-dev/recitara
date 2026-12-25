import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// What will happen, said in one breath, and the button that makes it happen. `flat` puts the two
// side by side, for the bar along the lower edge of a small window.
GridLayout {
    id: next

    required property MakeBridge bridge
    property bool flat: false

    signal listenWanted

    readonly property bool done: bridge.button === ""

    columns: flat ? 2 : 1
    columnSpacing: Theme.gap5
    rowSpacing: Theme.gap4

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.gap2

        Heading {
            Layout.fillWidth: true
            visible: !next.flat
            text: next.bridge.summary
            tightness: 1.4
        }

        Words {
            Layout.fillWidth: true
            visible: next.flat
            text: next.bridge.summary
            font: Theme.smallStrong
        }

        Words {
            Layout.fillWidth: true
            visible: text !== ""
            text: next.bridge.way
            font: Theme.small
            color: Theme.soft
        }

        Words {
            Layout.fillWidth: true
            visible: text !== ""
            text: next.bridge.obstacle
            color: Theme.wait
            Accessible.role: Accessible.AlertMessage
        }

        // What pressing the button fetches from the internet stands right above it.
        Words {
            Layout.fillWidth: true
            visible: next.flat && text !== ""
            text: next.bridge.downloadsInShort
            font: Theme.small
        }

        Words {
            Layout.fillWidth: true
            Layout.topMargin: Theme.gap2
            visible: !next.flat && next.bridge.downloads.length > 0
            text: "Downloaded first, because it is not on this computer yet:"
            font: Theme.smallStrong
        }

        Repeater {
            model: next.flat ? [] : next.bridge.downloads

            RowLayout {
                id: coming

                required property string modelData

                Layout.fillWidth: true
                spacing: Theme.gap2

                Icon {
                    Layout.alignment: Qt.AlignTop
                    name: "download"
                    size: 16
                    color: Theme.soft
                }

                Words {
                    Layout.fillWidth: true
                    text: coming.modelData
                    font: Theme.small
                }
            }
        }

        Repeater {
            model: next.bridge.missing

            Words {
                required property string modelData

                Layout.fillWidth: true
                text: modelData
                font: Theme.small
                color: Theme.wait
            }
        }
    }

    Button {
        Layout.fillWidth: !next.flat
        Layout.preferredHeight: next.flat ? Theme.controlLarge : Theme.sized(56)
        look: next.done ? "solid" : "go"
        size: "large"
        text: next.done ? "Listen to it" : next.bridge.button
        busy: next.bridge.busy === "make"
        onClicked: next.done ? next.listenWanted() : next.bridge.start()
    }
}
