pragma ComponentBehavior: Bound
import QtCore
import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The finished audiobook as files: at the top, because it is what all of this was for.
Rectangle {
    id: away

    required property TakeAwayBridge bridge

    readonly property var band: bridge.band
    readonly property bool copying: bridge.copying !== ""

    signal formatWanted

    function copy(only: string) {
        folders.only = only;
        folders.open();
    }

    implicitHeight: column.implicitHeight + 2 * Theme.gap4
    color: band.ready ? Theme.page : Qt.alpha(Theme.page, 0.55)

    Rectangle {
        visible: away.band.ready
        width: 6
        height: parent.height
        color: Theme.go
    }

    ColumnLayout {
        id: column

        x: Theme.gap5 + 6
        y: Theme.gap4
        width: parent.width - 2 * Theme.gap5 - 6
        spacing: Theme.gap3

        GridLayout {
            Layout.fillWidth: true
            columns: away.width < 760 ? 1 : 2
            columnSpacing: Theme.gap6
            rowSpacing: Theme.gap3

            ColumnLayout {
                Layout.alignment: Qt.AlignVCenter
                spacing: 2

                Heading {
                    Layout.fillWidth: true
                    text: away.band.title
                }

                Flow {
                    id: about

                    Layout.fillWidth: true
                    spacing: 6

                    Words {
                        width: Math.min(implicitWidth, about.width)
                        text: away.band.text
                        color: Theme.soft
                    }

                    Link {
                        text: "Change the format"
                        color: Theme.soft
                        onClicked: away.formatWanted()
                    }
                }
            }

            RowLayout {
                spacing: Theme.gap2

                Button {
                    visible: away.band.ready
                    look: "solid"
                    symbol: "copy"
                    text: away.copying ? away.bridge.copying : "Copy to a folder…"
                    busy: away.copying
                    onClicked: away.copy("")
                }

                Button {
                    visible: away.band.ready
                    symbol: "folder-open"
                    text: "Open the folder"
                    onClicked: away.bridge.openFolder()
                }

                Button {
                    look: away.band.ready && away.band.stale === "" ? "quiet" : "outline"
                    text: away.bridge.writing ? "Writing the files…" : away.band.write
                    busy: away.bridge.writing || away.bridge.busy === "write"
                    enabled: away.bridge.canWrite
                    onClicked: away.bridge.write()
                }
            }
        }

        Words {
            Layout.fillWidth: true
            visible: text !== ""
            text: away.band.stale
            color: Theme.wait
        }

        Problem {
            Layout.fillWidth: true
            visible: away.bridge.failure !== ""
            title: "The files were not written"
            text: away.bridge.failure
        }

        Disclosure {
            Layout.fillWidth: true
            visible: away.band.ready
            label: "Single files, and where they are"

            Words {
                Layout.fillWidth: true
                text: "They are in " + away.bridge.folder + ". Drag them from here to wherever you need them."
                color: Theme.soft
                wrapMode: Text.WrapAtWordBoundaryOrAnywhere
            }

            Lines {
                Layout.fillWidth: true
                Layout.rightMargin: -Theme.gap3
                label: "Finished files"
                most: 220
                rows: away.bridge.files
                delegate: OutputFileLine {
                    onCopyWanted: away.copy(name)
                    onFolderWanted: away.bridge.openFolder()
                }
            }
        }
    }

    FolderDialog {
        id: folders

        property string only: ""

        title: "Choose where to copy it"
        currentFolder: StandardPaths.writableLocation(StandardPaths.MusicLocation)
        onAccepted: away.bridge.copyTo(selectedFolder, only)
    }
}
