pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The books that were let go: each can go back on the shelf, or be deleted for good.
Dialog {
    id: dialog

    required property TrashBridge bridge

    title: "Trash"
    wide: 640
    onAboutToShow: bridge.look()

    Paragraph {
        Layout.fillWidth: true
        text: dialog.bridge.about
        color: Theme.soft
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: 0

        Repeater {
            model: dialog.bridge.books

            ColumnLayout {
                id: row

                required property string entry
                required property string title
                required property string author
                required property string about

                Layout.fillWidth: true
                spacing: Theme.gap3

                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 1
                    color: Theme.hair
                }

                GridLayout {
                    Layout.fillWidth: true
                    Layout.bottomMargin: Theme.gap3
                    columns: width < Theme.sized(460) ? 1 : 2
                    columnSpacing: Theme.gap4
                    rowSpacing: Theme.gap2

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2

                        Words {
                            Layout.fillWidth: true
                            text: row.title
                            font: Theme.strong
                        }

                        Words {
                            Layout.fillWidth: true
                            visible: text !== ""
                            text: row.author
                            color: Theme.soft
                        }

                        Words {
                            Layout.fillWidth: true
                            text: row.about
                            font: Theme.small
                            color: Theme.soft
                        }
                    }

                    RowLayout {
                        Layout.alignment: Qt.AlignTop
                        spacing: Theme.gap2

                        Button {
                            size: "small"
                            symbol: "rotate-ccw"
                            text: "Put it back"
                            Accessible.name: "Put “" + row.title + "” back on the shelf"
                            onClicked: dialog.bridge.takeBack(row.entry)
                        }

                        Button {
                            size: "small"
                            look: "quiet"
                            text: "Delete…"
                            Accessible.name: "Delete “" + row.title + "” for good"
                            onClicked: {
                                farewell.entry = row.entry;
                                farewell.name = row.title;
                                farewell.open();
                            }
                        }
                    }
                }
            }
        }
    }

    ConfirmDialog {
        id: farewell

        property string entry
        property string name

        title: "Delete “" + name + "” for good?"
        text: dialog.bridge.beforeDeleting(entry)
        yes: "Delete it for good"
        no: "Keep it"
        onAgreed: dialog.bridge.delete(entry)
    }

    ConfirmDialog {
        id: clearing

        title: "Empty the trash?"
        text: dialog.bridge.beforeEmptying
        yes: "Empty the trash"
        no: "Keep everything"
        onAgreed: dialog.bridge.clear()
    }

    answers: [
        Button {
            visible: !dialog.bridge.empty
            symbol: "trash"
            text: "Empty the trash…"
            onClicked: clearing.open()
        },
        Button {
            text: "Close"
            look: "solid"
            onClicked: dialog.close()
        }
    ]
}
