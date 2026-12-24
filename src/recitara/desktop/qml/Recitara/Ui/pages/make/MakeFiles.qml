pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// What kind of files come out, and where they are. High resolution is one step further in.
ColumnLayout {
    id: files

    required property ChoicesBridge bridge
    required property string folder

    signal folderWanted

    component Formats: ColumnLayout {
        id: formats

        property alias options: options.model

        spacing: Theme.gap3

        Repeater {
            id: options

            CheckBox {
                required property var modelData

                Layout.fillWidth: true
                text: modelData.label
                hint: modelData.about
                on: modelData.on
                // Without any format there would be nothing to take home.
                fixed: modelData.fixed
                onChosen: on => files.bridge.setFormat(modelData.format, on)
            }
        }
    }

    spacing: Theme.gap4

    Heading {
        Layout.fillWidth: true
        text: "Files"
    }

    Formats {
        Layout.fillWidth: true
        options: files.bridge.commonFormats
    }

    Disclosure {
        Layout.fillWidth: true
        label: "More formats and high resolution"
        open: files.bridge.usesOthers

        Formats {
            Layout.fillWidth: true
            options: files.bridge.otherFormats
        }

        GridLayout {
            Layout.fillWidth: true
            Layout.topMargin: Theme.gap2
            columns: width < 460 ? 1 : 2
            columnSpacing: Theme.gap6
            rowSpacing: Theme.gap4

            Select {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.alignment: Qt.AlignTop
                label: "Quality of MP3, M4B and the like"
                options: files.bridge.qualities
                value: files.bridge.values.output.bitrate_kbps
                onPicked: value => files.bridge.choose("output.bitrate_kbps", value)
            }

            Select {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.alignment: Qt.AlignTop
                label: "Resolution"
                hint: files.bridge.resolutionHint
                options: files.bridge.resolutions
                value: files.bridge.resolution
                onPicked: value => files.bridge.setResolution(value)
            }
        }
    }

    Rectangle {
        Layout.fillWidth: true
        Layout.topMargin: Theme.gap2
        implicitHeight: place.implicitHeight + 2 * Theme.gap4
        color: Theme.well

        RowLayout {
            id: place

            anchors.verticalCenter: parent.verticalCenter
            x: Theme.gap4
            width: parent.width - 2 * Theme.gap4
            spacing: Theme.gap4

            ColumnLayout {
                spacing: 2

                Words {
                    text: "They come into this folder"
                    color: Theme.soft
                }

                Words {
                    Layout.fillWidth: true
                    text: files.folder
                    font: Theme.strong
                    // A path has few places where a line may break.
                    wrapMode: Text.WrapAnywhere
                }
            }

            Button {
                Layout.alignment: Qt.AlignVCenter
                symbol: "folder-open"
                text: "Open the folder"
                onClicked: files.folderWanted()
            }
        }
    }
}
