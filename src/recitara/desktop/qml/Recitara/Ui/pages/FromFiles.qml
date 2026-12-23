pragma ComponentBehavior: Bound
import QtCore
import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The way in for books on this computer: chosen, or dropped anywhere on the page.
Rectangle {
    id: way

    required property NewBookBridge bridge
    // Whether something is held over the page right now.
    property bool pointedAt: false

    readonly property int inset: width < 560 ? Theme.gap5 : Theme.gap6

    implicitHeight: column.implicitHeight + 2 * inset
    color: Theme.page

    ColumnLayout {
        id: column

        x: way.inset
        y: way.inset
        width: parent.width - 2 * way.inset
        spacing: Theme.gap4

        Heading {
            Layout.fillWidth: true
            text: "From your computer"
            font: Theme.heading
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: Math.max(336, invitation.implicitHeight + 2 * Theme.gap5)
            visible: !way.bridge.chosen
            radius: Theme.round
            color: way.pointedAt ? Theme.goTint : "transparent"

            DashedFrame {
                anchors.fill: parent
                color: way.pointedAt ? Theme.go : Theme.edge
            }

            ColumnLayout {
                id: invitation

                anchors.centerIn: parent
                width: parent.width - 2 * Theme.gap5
                spacing: Theme.gap3

                Icon {
                    Layout.alignment: Qt.AlignHCenter
                    name: "book-open"
                    size: 40
                    thickness: 1.5
                    color: Theme.soft
                }

                Heading {
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    text: way.bridge.looking ? "Looking at the files…" : "Drop a book here"
                    font: Theme.heading
                }

                Paragraph {
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    text: "EPUB, text, Word, PDF, web page or Markdown.\nOne file, or a folder with one file per chapter."
                    color: Theme.soft
                }

                Flow {
                    id: ways

                    // As wide as its buttons, so that they can stand in the middle.
                    Layout.preferredWidth: files.implicitWidth + folder.implicitWidth + spacing
                    Layout.maximumWidth: invitation.width
                    Layout.alignment: Qt.AlignHCenter
                    Layout.topMargin: Theme.gap2
                    spacing: Theme.gap2

                    Button {
                        id: files

                        look: "solid"
                        text: "Choose files"
                        enabled: !way.bridge.looking
                        onClicked: fileDialog.open()
                    }

                    Button {
                        id: folder

                        text: "Choose a folder"
                        enabled: !way.bridge.looking
                        onClicked: folderDialog.open()
                    }
                }
            }
        }

        Loader {
            Layout.fillWidth: true
            active: way.bridge.chosen
            visible: active
            sourceComponent: ReadingOptions {
                bridge: way.bridge
            }
        }
    }

    FileDialog {
        id: fileDialog

        title: "Choose a book"
        fileMode: FileDialog.OpenFiles
        nameFilters: way.bridge.filters
        currentFolder: StandardPaths.writableLocation(StandardPaths.DocumentsLocation)
        onAccepted: way.bridge.take(selectedFiles)
    }

    FolderDialog {
        id: folderDialog

        title: "Choose a folder with one file per chapter"
        currentFolder: StandardPaths.writableLocation(StandardPaths.DocumentsLocation)
        onAccepted: way.bridge.take([selectedFolder])
    }
}
