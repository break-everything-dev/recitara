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
        (people.reveal(bridge.openRow) as CastEntry)?.take();
    }

    // Opens somebody, and the keyboard goes along.
    function enter(character: string) {
        bridge.show(character);
        panelWanted();
    }

    // Out of the folded column and back to the whole cast.
    Keys.onEscapePressed: event => {
        event.accepted = slim;
        if (slim)
            bridge.showAll();
    }

    // Whoever was opened from elsewhere should be in sight here, too.
    readonly property string open: bridge.chosen ? bridge.open : ""

    onOpenChanged: _find()
    onSlimChanged: {
        people.hold(bridge.openRow);
        _find();
    }
    Component.onCompleted: _find()

    function _find() {
        if (open !== "")
            people.reveal(bridge.openRow);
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
            height: people.y + people.height + Theme.gap5
            color: Theme.page

            ColumnLayout {
                id: head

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
                    id: line

                    readonly property real beside: adding.implicitWidth + actions.implicitWidth + 2 * spacing
                    readonly property bool together: title.implicitWidth + beside <= width

                    Layout.fillWidth: true
                    Layout.topMargin: Theme.gap5
                    visible: !list.slim
                    spacing: Theme.gap3

                    Heading {
                        id: title

                        width: line.together ? line.width - line.beside : line.width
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
                            tip: "Into a file, for the next book of the series or another computer"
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
                id: nobody

                x: sheet.inset
                y: head.height
                width: parent.width - 2 * sheet.inset
                topPadding: Theme.gap5
                visible: people.count === 0
                text: "Nobody matches. " + list.bridge.count + " are in this book altogether."
                Accessible.role: Accessible.AlertMessage
            }

            LongList {
                id: people

                y: head.height + (nobody.visible ? nobody.height : 0)
                width: parent.width
                view: list
                guess: Theme.sized(list.slim ? 44 : 88)
                model: list.bridge.people
                current: list.bridge.openRow
                Accessible.name: "Cast"

                delegate: LongListRow {
                    id: place

                    required property var model

                    readonly property bool current: index === people.current

                    within: people
                    sourceComponent: CastEntry {
                        character: place.model.character
                        heading: place.model.heading
                        name: place.model.name
                        aliases: place.model.aliases
                        phrases: place.model.phrases
                        more: place.model.more
                        lines: place.model.lines
                        share: place.model.share
                        hue: place.model.hue
                        locked: place.model.locked
                        role: place.model.role
                        within: people
                        inset: sheet.inset
                        slim: list.slim
                        open: place.current && (list.follows || list.bridge.chosen)
                        reachable: place.current
                        sound: list.loudspeaker.track === place.model.track ? list.loudspeaker.state : "idle"
                        menu: choices
                        onHeard: list.bridge.hear(character)
                        onMenuWanted: choices.show(this)
                        onArrived: if (list.follows)
                            list.bridge.show(character)
                        onShown: attribute => list.bridge.show(character, attribute)
                        onEntered: list.enter(character)
                    }
                }
            }
        }
    }

    Menu {
        id: choices

        // And not the entry itself, which may be gone once somebody has scrolled.
        property string character
        property string name
        property bool locked

        function show(entry: CastEntry) {
            character = entry.character;
            name = entry.name;
            locked = entry.locked;
        }

        MenuItem {
            symbol: "play"
            text: "Hear the voice"
            keys: "Space"
            onTriggered: list.bridge.hear(choices.character)
        }
        MenuItem {
            symbol: "eye"
            text: "Show everything about " + choices.name
            keys: "Return"
            onTriggered: list.enter(choices.character)
        }
        MenuLine {}
        MenuItem {
            symbol: choices.locked ? "lock-open" : "lock"
            text: choices.locked ? "Unlock this voice" : "Lock this voice"
            onTriggered: list.bridge.lock(choices.character, !choices.locked)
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
