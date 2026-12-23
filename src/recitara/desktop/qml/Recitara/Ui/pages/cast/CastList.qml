pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The cast as in a programme: by the size of the part, then by the number of lines.
Scroll {
    id: list

    required property CastBridge bridge
    required property Loudspeaker loudspeaker
    required property int sheetWidth
    required property int margin
    // Names only, while a panel takes most of the room.
    property bool slim: false
    // The panel shows whoever the arrow keys lead to.
    property bool follows: true

    signal bringWanted
    signal panelWanted

    // Puts the keyboard on whoever is open.
    function take() {
        for (let i = 0; i < people.count; ++i) {
            const entry = people.itemAt(i) as CastEntry;
            if (entry.character === bridge.open)
                entry.take();
        }
    }

    // Whoever was opened from elsewhere should be in sight here, too.
    readonly property string open: bridge.chosen ? bridge.open : ""

    onOpenChanged: arrival.restart()
    onSlimChanged: arrival.restart()

    Timer {
        id: arrival

        interval: 50
        onTriggered: {
            for (let i = 0; i < people.count; ++i) {
                const entry = people.itemAt(i) as CastEntry;
                if (entry.character === list.open)
                    list.reveal(entry);
            }
        }
    }

    Shortcut {
        sequences: [StandardKey.Find]
        onActivated: {
            list.toTop();
            search.forceActiveFocus(Qt.ShortcutFocusReason);
            search.editor.selectAll();
        }
    }

    Item {
        width: list.sheetWidth
        height: sheet.y + sheet.height + list.margin

        Rectangle {
            id: sheet

            readonly property int inset: list.slim ? Theme.gap3 : Theme.gap5

            y: list.margin
            width: parent.width
            height: column.height + Theme.gap5
            color: Theme.page

            Column {
                id: column

                width: parent.width

                ColumnLayout {
                    x: sheet.inset
                    width: parent.width - 2 * sheet.inset
                    spacing: Theme.gap4

                    Button {
                        Layout.topMargin: Theme.gap3
                        Layout.leftMargin: -6
                        visible: list.slim
                        size: "small"
                        look: "quiet"
                        symbol: "arrow-left"
                        text: "The whole cast"
                        onClicked: list.bridge.showAll()
                    }

                    Flow {
                        id: head

                        readonly property real beside: adding.implicitWidth + actions.implicitWidth + 2 * spacing
                        readonly property bool together: title.implicitWidth + beside <= width

                        Layout.fillWidth: true
                        Layout.topMargin: Theme.gap5
                        visible: !list.slim
                        spacing: Theme.gap3

                        Heading {
                            id: title

                            width: head.together ? head.width - head.beside : head.width
                            level: 1
                            text: "Cast"
                        }

                        Button {
                            id: adding

                            size: "small"
                            look: "quiet"
                            symbol: "plus"
                            text: "Add a character"
                            onClicked: list.bridge.newcomer.begin()
                        }

                        Row {
                            id: actions

                            Button {
                                size: "small"
                                look: "quiet"
                                symbol: "upload"
                                text: "Bring voices from another book"
                                onClicked: list.bringWanted()
                            }

                            Button {
                                size: "small"
                                look: "quiet"
                                symbol: "download"
                                text: "Save this cast"
                                busy: list.bridge.transfer.busy === "save"
                                onClicked: {
                                    // Anew each time: afterwards the dialog holds what was chosen last.
                                    saving.currentFolder = list.bridge.transfer.folder;
                                    saving.selectedFile = list.bridge.transfer.suggested;
                                    saving.open();
                                }
                            }
                        }
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: list.slim || width < 380 ? 1 : 2
                        columnSpacing: Theme.gap4
                        rowSpacing: Theme.gap3

                        SearchField {
                            id: search

                            Layout.fillWidth: true
                            label: "Find a character"
                            labelHidden: list.slim
                            placeholder: list.slim ? "Find" : ""
                            onEdited: text => list.bridge.search(text)
                        }

                        Select {
                            Layout.preferredWidth: 192
                            Layout.fillWidth: parent.columns === 1
                            visible: !list.slim || list.bridge.filter !== "all"
                            label: "Show"
                            labelHidden: list.slim
                            options: list.bridge.filters
                            value: list.bridge.filter
                            onPicked: value => list.bridge.setFilter(value)
                        }
                    }

                    Flow {
                        Layout.fillWidth: true
                        visible: !list.slim
                        spacing: Theme.gap4

                        Words {
                            text: "How we know:"
                            font: Theme.small
                            color: Theme.soft
                        }

                        Repeater {
                            model: ["documented", "inferred", "user"]

                            Marked {
                                required property string modelData

                                basis: modelData
                                text: Known.labels[modelData]
                                font: Theme.small
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.leftMargin: -sheet.inset
                        Layout.rightMargin: -sheet.inset
                        Layout.preferredHeight: 1
                        color: Theme.hair
                    }
                }

                Words {
                    x: sheet.inset
                    width: parent.width - 2 * sheet.inset
                    topPadding: Theme.gap5
                    visible: people.count === 0
                    text: "Nobody matches. " + list.bridge.count + " are in this book altogether."
                    Accessible.role: Accessible.AlertMessage
                }

                Repeater {
                    id: people

                    model: list.bridge.people

                    CastEntry {
                        width: column.width
                        within: column
                        inset: sheet.inset
                        slim: list.slim
                        open: list.bridge.open === character && (list.follows || list.bridge.chosen)
                        reachable: list.bridge.open === character
                        sound: list.loudspeaker.track === track ? list.loudspeaker.state : "idle"
                        onHeard: list.bridge.hear(character)
                        menu: choices
                        onMenuWanted: choices.entry = this
                        onArrived: if (list.follows)
                            list.bridge.show(character)
                        onShown: attribute => list.bridge.show(character, attribute)
                        onEntered: {
                            list.bridge.show(character);
                            list.panelWanted();
                        }
                    }
                }
            }
        }
    }

    Menu {
        id: choices

        property CastEntry entry: null

        MenuItem {
            symbol: "play"
            text: "Hear the voice"
            keys: "Space"
            onTriggered: choices.entry.heard()
        }
        MenuItem {
            symbol: "eye"
            text: "Show everything about " + (choices.entry?.name ?? "")
            keys: "Return"
            onTriggered: choices.entry.entered()
        }
        MenuLine {}
        MenuItem {
            symbol: choices.entry?.locked ? "lock-open" : "lock"
            text: choices.entry?.locked ? "Unlock this voice" : "Lock this voice"
            onTriggered: list.bridge.lock(choices.entry.character, !choices.entry.locked)
        }
    }

    FileDialog {
        id: saving

        title: "Save this cast"
        fileMode: FileDialog.SaveFile
        nameFilters: ["Casts (*.cast.zip)"]
        onAccepted: list.bridge.transfer.save(selectedFile.toString())
    }
}
