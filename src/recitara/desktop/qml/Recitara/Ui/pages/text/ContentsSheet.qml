pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The first page of the book: its title, the table of contents, and what is not read aloud.
Rectangle {
    id: sheet

    required property TextBridge bridge
    required property Navigation navigation

    readonly property int inset: Math.max(Theme.gap5, Math.min(Theme.gap8, Math.round(width * 0.1)))

    implicitHeight: column.y + column.implicitHeight + Theme.gap8
    color: Theme.page

    ColumnLayout {
        id: column

        x: sheet.inset
        y: Theme.gap8
        width: parent.width - 2 * sheet.inset
        spacing: Theme.gap7

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.gap2

            Heading {
                Layout.fillWidth: true
                level: 1
                text: sheet.bridge.title
                horizontalAlignment: Text.AlignHCenter
                tightness: 1.08
                font: Qt.font({
                    family: Theme.titleFamily,
                    weight: Font.Bold,
                    pixelSize: sheet.width < 520 ? Theme.text2xl : Theme.text3xl,
                    letterSpacing: -0.6
                })
            }

            Words {
                Layout.fillWidth: true
                visible: text !== ""
                text: sheet.bridge.author
                font: Theme.large
                color: Theme.soft
                horizontalAlignment: Text.AlignHCenter
            }

            Button {
                Layout.alignment: Qt.AlignHCenter
                size: "small"
                look: "quiet"
                symbol: "pencil"
                text: "Edit title, author and cover"
                onClicked: details.open()
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.bottomMargin: -Theme.gap4
            implicitHeight: doubts.implicitHeight + 2 * Theme.gap4
            visible: sheet.bridge.doubts.length > 0
            color: Theme.waitTint
            Accessible.role: Accessible.Note
            Accessible.name: "Worth a look before you go on"

            Rectangle {
                width: 4
                height: parent.height
                color: Theme.wait
            }

            ColumnLayout {
                id: doubts

                x: Theme.gap4 + 4
                y: Theme.gap4
                width: parent.width - x - Theme.gap4
                spacing: Theme.gap2

                Heading {
                    Layout.fillWidth: true
                    text: "Worth a look before you go on"
                }

                Repeater {
                    model: sheet.bridge.doubts

                    Paragraph {
                        required property string modelData

                        Layout.fillWidth: true
                        text: modelData
                    }
                }

                Paragraph {
                    Layout.fillWidth: true
                    text: "If the chapters are wrong, add the book again and say there how its chapters begin."
                }

                Button {
                    size: "small"
                    text: "Add it again"
                    onClicked: sheet.navigation.openNew()
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.gap3

            Heading {
                Layout.fillWidth: true
                text: "Contents"
            }

            Words {
                Layout.fillWidth: true
                Layout.topMargin: -Theme.gap1
                text: "A chapter without a tick is left out of the audiobook. Nothing is deleted."
                font: Theme.small
                color: Theme.soft
            }

            Column {
                Layout.fillWidth: true
                Accessible.role: Accessible.List
                Accessible.name: "Contents"

                Repeater {
                    model: sheet.bridge.chapters

                    ContentsRow {
                        width: parent.width
                        onRenamed: title => sheet.bridge.rename(chapter, title)
                        onWanted: included => sheet.bridge.include(chapter, included)
                        onOpened: sheet.navigation.openPart("script", String(chapter))
                    }
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.gap3

            Heading {
                Layout.fillWidth: true
                text: "Not read aloud"
            }

            Omissions {
                Layout.fillWidth: true
                bridge: sheet.bridge
            }
        }
    }

    BookDetails {
        id: details

        bridge: sheet.bridge.details
    }
}
