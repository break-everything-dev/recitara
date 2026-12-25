pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Some chapters instead of the whole book, with a tick for each or written as "1-3, 7". `bridge`
// is a ChapterChoice.
Dialog {
    id: dialog

    required property ChapterChoice bridge

    title: "Choose chapters"
    wide: 620
    onAboutToShow: bridge.open()

    Paragraph {
        Layout.fillWidth: true
        text: dialog.bridge.summary
    }

    TextField {
        id: field

        Layout.fillWidth: true
        label: "Chapters"
        placeholder: "1-3, 7"
        error: dialog.bridge.error
        onEdited: text => dialog.bridge.type(text)
        onSettled: text => dialog.bridge.settle(text)

        FieldValue {
            into: field
            value: dialog.bridge.typed
        }
    }

    Switch {
        Layout.fillWidth: true
        visible: dialog.bridge.againPossible
        label: "Record again what is finished"
        hint: "Otherwise a chapter that is up to date stays as it is."
        on: dialog.bridge.again
        onToggled: on => dialog.bridge.setAgain(on)
    }

    Row {
        spacing: Theme.gap2

        Button {
            size: "small"
            text: "All"
            Accessible.name: "Tick all chapters"
            onClicked: dialog.bridge.tickAll(true)
        }

        Button {
            size: "small"
            text: "None"
            Accessible.name: "Tick no chapter"
            onClicked: dialog.bridge.tickAll(false)
        }
    }

    // A long novel has hundreds of chapters, so they are only there while somebody looks.
    Loader {
        Layout.fillWidth: true
        Layout.rightMargin: Theme.gap3
        active: dialog.visible
        sourceComponent: Column {
            Accessible.role: Accessible.List
            Accessible.name: "Chapters"

            Repeater {
                model: dialog.bridge.rows

                RowLayout {
                    id: row

                    required property int chapter
                    required property string name
                    required property string note
                    required property bool on

                    width: parent?.width ?? 0
                    height: Theme.sized(36)
                    spacing: Theme.gap3

                    CheckBox {
                        Layout.fillWidth: true
                        text: row.name
                        on: row.on
                        Accessible.description: row.note
                        onChosen: on => dialog.bridge.tick(row.chapter, on)
                    }

                    Words {
                        text: row.note
                        font: Theme.small
                        color: Theme.soft
                        wrapMode: Text.NoWrap
                        Accessible.ignored: true
                    }
                }
            }
        }
    }

    answers: [
        Button {
            text: "Cancel"
            look: "quiet"
            onClicked: dialog.close()
        },
        Button {
            visible: dialog.bridge.unread
            text: "Only read them"
            onClicked: {
                dialog.close();
                dialog.bridge.read();
            }
        },
        Button {
            look: "go"
            text: dialog.bridge.button
            enabled: dialog.bridge.any
            onClicked: {
                dialog.close();
                dialog.bridge.go();
            }
        }
    ]
}
