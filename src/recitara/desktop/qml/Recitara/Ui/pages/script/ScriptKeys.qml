pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// The keys that work in the script.
Dialog {
    id: dialog

    readonly property var keys: [["↑ ↓", "Move from line to line"], ["Enter", "Change the line"], ["Space", "Hear the line"], ["N", "Next line to check"], ["Shift N", "Previous line to check"], ["Y", "Yes, that is the right voice"], ["S", "Add a sound to the line"], [copy.nativeText, "Copy the marked words, or the line"], ["Esc", "Close the note"]]

    title: "Keys for the script"

    Shortcut {
        id: copy

        enabled: false
        sequences: [StandardKey.Copy]
    }

    Paragraph {
        Layout.fillWidth: true
        text: "Click a line first, or move to the text with Tab. To add a sound at certain words, mark them."
    }

    Repeater {
        model: dialog.keys

        RowLayout {
            id: row

            required property var modelData

            spacing: Theme.gap4

            Item {
                implicitWidth: Theme.sized(80)
                implicitHeight: Theme.sized(28)

                Rectangle {
                    width: cap.implicitWidth + 2 * Theme.gap2
                    height: parent.height
                    radius: Theme.round
                    color: Theme.page
                    border.width: 1
                    border.color: Theme.edge

                    Words {
                        id: cap

                        anchors.centerIn: parent
                        text: row.modelData[0]
                        font: Theme.smallStrong
                        wrapMode: Text.NoWrap
                    }
                }
            }

            Words {
                Layout.fillWidth: true
                text: row.modelData[1]
            }
        }
    }
}
