pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// How names and rare words are said. The page keeps its spelling; only the ear notices.
Dialog {
    id: dialog

    required property PronunciationsBridge bridge

    function _add() {
        if (written.text.trim() !== "" && spoken.text.trim() !== "")
            bridge.add(written.text, spoken.text);
    }

    title: "How words are said"
    onAboutToShow: bridge.open()
    onOpened: written.forceActiveFocus(Qt.TabFocusReason)

    Connections {
        target: dialog.bridge

        function onAdded() {
            written.text = spoken.text = "";
            written.forceActiveFocus(Qt.TabFocusReason);
        }
    }

    Paragraph {
        Layout.fillWidth: true
        text: "If a name sounds wrong, write it the way it should sound. The text of the book does not change."
    }

    Loading {
        visible: !dialog.bridge.ready && dialog.bridge.problem === ""
        what: "the list"
    }

    Problem {
        Layout.fillWidth: true
        visible: dialog.bridge.problem !== ""
        title: "Could not fetch the list"
        text: dialog.bridge.problem
        action: "Try again"
        onActed: dialog.bridge.reload()
    }

    ColumnLayout {
        Layout.fillWidth: true
        visible: dialog.bridge.entries.length > 0
        spacing: 0

        Repeater {
            model: dialog.bridge.entries

            RowLayout {
                id: entry

                required property var modelData

                Layout.fillWidth: true

                Words {
                    text: entry.modelData.written
                    font: Theme.strong
                    wrapMode: Text.NoWrap
                }

                Words {
                    Layout.fillWidth: true
                    text: "sounds like “" + entry.modelData.spoken + "”"
                }

                IconButton {
                    label: "Forget " + entry.modelData.written
                    symbol: "x"
                    onClicked: dialog.bridge.forget(entry.modelData.written)
                }
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        visible: dialog.bridge.ready
        spacing: Theme.gap3

        TextField {
            id: written

            Layout.fillWidth: true
            label: "In the book"
            placeholder: "Canterville"
            onAccepted: spoken.forceActiveFocus(Qt.TabFocusReason)
        }

        TextField {
            id: spoken

            Layout.fillWidth: true
            label: "Sounds like"
            placeholder: "Can-ter-vill"
            onAccepted: dialog._add()
        }

        Button {
            Layout.alignment: Qt.AlignBottom
            look: "solid"
            text: "Add"
            busy: dialog.bridge.busy !== ""
            enabled: !busy && written.text.trim() !== "" && spoken.text.trim() !== ""
            onClicked: dialog._add()
        }
    }
}
