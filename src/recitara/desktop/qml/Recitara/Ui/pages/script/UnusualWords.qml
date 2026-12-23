pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The words a voice might stumble over, those that need an ear first. The page keeps its spelling;
// only the ear notices a change.
Dialog {
    id: dialog

    required property UnusualWordsBridge bridge

    title: "Names and unusual words"
    wide: 760
    // As high as it can use, however few words a search leaves: the field must not jump about.
    height: Math.min(Theme.sized(760), (parent?.height ?? 600) - 2 * Theme.gap4)
    onAboutToShow: {
        search.text = "";
        bridge.open();
    }
    onOpened: search.forceActiveFocus(Qt.TabFocusReason)
    onClosed: bridge.loudspeaker.stop()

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

    Paragraph {
        Layout.fillWidth: true
        visible: dialog.bridge.ready
        text: dialog.bridge.summary
    }

    SearchField {
        id: search

        Layout.fillWidth: true
        visible: dialog.bridge.ready
        label: "Find a word, or add one"
        onEdited: words => dialog.bridge.search(words)
    }

    ColumnLayout {
        Layout.fillWidth: true
        visible: dialog.bridge.ready && list.count > 0
        spacing: 0
        Accessible.role: Accessible.List
        Accessible.name: dialog.title

        Repeater {
            id: list

            model: dialog.bridge.rows

            UnusualWord {
                bridge: dialog.bridge
            }
        }
    }

    Button {
        visible: dialog.bridge.ready && dialog.bridge.hidden > 0
        look: "quiet"
        text: "Show more"
        onClicked: dialog.bridge.showMore()
    }

    UnusualWordForm {
        Layout.fillWidth: true
        visible: dialog.bridge.ready && dialog.bridge.missing !== ""
        bridge: dialog.bridge
        word: dialog.bridge.missing
        lead: "“" + dialog.bridge.missing + "” is not on the list. If the voice says it wrongly, write how it should sound."
    }
}
