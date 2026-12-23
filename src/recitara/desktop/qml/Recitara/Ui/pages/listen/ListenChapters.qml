pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// What can be heard, chapter by chapter.
Column {
    id: list

    required property ListenBridge bridge
    required property Navigation navigation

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
            onDesk: true
            reachable: current
            label: name + ", " + note + (playing ? ", playing" : "")
            onClicked: list.bridge.open(chapter)

            ContextMenu {
                menu: choices
                keysOf: row
                onOpening: {
                    choices.chapter = row.chapter;
                    choices.playing = row.playing;
                }
            }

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

    Menu {
        id: choices

        property int chapter: -1
        property bool playing: false

        MenuItem {
            visible: !choices.playing
            symbol: "play"
            text: "Play it"
            onTriggered: list.bridge.hear(choices.chapter)
        }
        MenuItem {
            symbol: "file-text"
            text: "Open the script"
            onTriggered: list.navigation.openPart("script", String(choices.chapter))
        }
    }
}
