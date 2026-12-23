pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Takes over the voices of an earlier book: those in the library first, then a file. Afterwards it
// says what became of everybody.
Dialog {
    id: dialog

    required property CastTransferBridge bridge

    title: bridge.done ? "Voices from the other book" : "Bring voices from another book"
    onAboutToShow: bridge.begin()

    ColumnLayout {
        Layout.fillWidth: true
        visible: !dialog.bridge.done
        spacing: Theme.gap4

        Paragraph {
            Layout.fillWidth: true
            text: "People who are in both books keep the voice they have there. For somebody whose voice should not be used again, say so in the other book first."
        }

        Problem {
            Layout.fillWidth: true
            visible: dialog.bridge.failure !== ""
            title: "The voices could not be brought here"
            text: dialog.bridge.failure
        }

        Loaded {
            Layout.fillWidth: true
            of: dialog.bridge
            what: "your books"

            ColumnLayout {
                spacing: 0

                Words {
                    Layout.fillWidth: true
                    visible: books.count === 0
                    text: "No other book in your library has a cast yet."
                    color: Theme.soft
                }

                Repeater {
                    id: books

                    model: dialog.bridge.sources

                    ListRow {
                        id: source

                        required property var modelData

                        Layout.fillWidth: true
                        label: modelData.title
                        enabled: dialog.bridge.busy === ""
                        opacity: enabled ? 1 : 0.5
                        verticalPadding: Theme.gap2
                        onClicked: dialog.bridge.bringFrom(modelData.book)

                        RowLayout {
                            width: parent.width
                            spacing: Theme.gap4

                            Cover {
                                Layout.preferredWidth: 40
                                Layout.preferredHeight: 60
                                binding: source.modelData.binding
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0

                                Words {
                                    Layout.fillWidth: true
                                    text: source.modelData.title
                                    font: Theme.strong
                                    Accessible.ignored: true
                                }

                                Words {
                                    Layout.fillWidth: true
                                    visible: text !== ""
                                    text: source.modelData.author
                                    color: Theme.soft
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        visible: dialog.bridge.done
        spacing: 0

        Paragraph {
            Layout.fillWidth: true
            Layout.bottomMargin: Theme.gap4
            text: dialog.bridge.headline
        }

        Repeater {
            model: dialog.bridge.entries

            ColumnLayout {
                id: entry

                required property var modelData

                Layout.fillWidth: true
                spacing: Theme.gap2

                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 1
                    color: Theme.hair
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.bottomMargin: Theme.gap2
                    spacing: Theme.gap4

                    Words {
                        Layout.preferredWidth: Theme.sized(200)
                        Layout.alignment: Qt.AlignTop
                        text: entry.modelData.name
                        font: Theme.strong
                    }

                    Words {
                        Layout.fillWidth: true
                        text: entry.modelData.words
                    }
                }
            }
        }
    }

    answers: [
        Button {
            visible: !dialog.bridge.done
            symbol: "folder-open"
            text: "Take them from a file…"
            busy: dialog.bridge.busy === "bring"
            onClicked: chooser.open()
        },
        Button {
            visible: dialog.bridge.done
            look: "solid"
            text: "Done"
            onClicked: dialog.close()
        }
    ]

    FileDialog {
        id: chooser

        title: "Take voices from a file"
        nameFilters: ["Casts (*.cast.zip *.zip *.json)"]
        onAccepted: dialog.bridge.bringFile(selectedFile.toString())
    }
}
