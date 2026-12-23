pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// What can be heard, chapter by chapter.
Column {
    id: list

    required property ListenBridge bridge

    Accessible.role: Accessible.List
    Accessible.name: "Chapters"

    Heading {
        width: parent.width
        text: "Chapters"
    }

    Words {
        width: parent.width
        bottomPadding: Theme.gap3
        text: list.bridge.recordedLength
        font: Theme.small
        color: Theme.soft
    }

    Repeater {
        model: list.bridge.chapters

        ListRow {
            id: row

            required property int chapter
            required property string name
            required property string note
            required property bool playing

            required current

            width: list.width
            verticalPadding: Theme.gap2
            label: name + ", " + note + (playing ? ", playing" : "")
            onClicked: list.bridge.open(chapter)

            RowLayout {
                width: parent.width
                spacing: Theme.gap2

                ColumnLayout {
                    spacing: 0

                    Words {
                        Layout.fillWidth: true
                        text: row.name
                        font: Theme.strong
                        maximumLineCount: 2
                        elide: Text.ElideRight
                        Accessible.ignored: true
                    }

                    Words {
                        Layout.fillWidth: true
                        text: row.note
                        font: Theme.small
                        color: Theme.soft
                        Accessible.ignored: true
                    }
                }

                Icon {
                    visible: row.playing
                    name: "volume-2"
                    color: Theme.go
                }
            }
        }
    }
}
