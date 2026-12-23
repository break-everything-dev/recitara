import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// A chapter in the table of contents: its name, how long it takes, and whether it is read.
//
// Up and Down go from chapter to chapter, Space leaves one out or takes it back, F2 renames it,
// and Enter opens its script.
T.ItemDelegate {
    id: row

    required property int chapter
    required property string name
    required property string title
    required property string words
    required property string length
    required property bool included
    required property bool scripted

    property bool renaming: false

    signal renamed(string title)
    signal wanted(bool included)
    signal opened

    function _go(step: int) {
        const rows = Array.from(parent.children).filter(item => item instanceof ContentsRow);
        rows[rows.indexOf(row) + step]?.forceActiveFocus(Qt.TabFocusReason);
    }

    function _rename() {
        renaming = true;
        field.text = title;
        field.forceActiveFocus(Qt.TabFocusReason);
        field.editor.selectAll();
    }

    function _done(save: bool) {
        if (!renaming)
            return;
        renaming = false;
        if (save)
            renamed(field.text);
        row.forceActiveFocus(Qt.OtherFocusReason);
    }

    implicitHeight: Math.max(Theme.sized(44), line.implicitHeight + 2 * Theme.gap1)
    hoverEnabled: true
    Accessible.role: Accessible.ListItem
    Accessible.name: name + ", " + length
    Accessible.description: words
    Accessible.checkable: true
    Accessible.checked: included
    Keys.onUpPressed: _go(-1)
    Keys.onDownPressed: _go(1)
    Keys.onSpacePressed: wanted(!included)
    Keys.onReturnPressed: opened()
    Keys.onEnterPressed: opened()
    Keys.onPressed: event => {
        if (event.key === Qt.Key_F2) {
            _rename();
            event.accepted = true;
        }
    }
    onDoubleClicked: _rename()

    contentItem: Item {
        implicitHeight: line.implicitHeight

        RowLayout {
            id: line

            width: parent.width
            height: parent.height
            spacing: Theme.gap2

            Words {
                id: called

                Layout.fillWidth: true
                Layout.maximumWidth: implicitWidth + 1
                visible: !row.renaming
                text: row.name
                font.family: Theme.bookFamily
                font.pixelSize: Theme.sized(17)
                font.strikeout: !row.included
                color: row.included ? Theme.ink : Theme.soft
                Accessible.ignored: true
            }

            TextField {
                id: field

                Layout.fillWidth: true
                Layout.preferredWidth: 1
                visible: row.renaming
                label: "New name for " + row.name
                labelHidden: true
                fromBook: true
                // Not onAccepted: the key would go on to the row, which opens the script.
                Keys.onReturnPressed: row._done(true)
                Keys.onEnterPressed: row._done(true)
                Keys.onEscapePressed: row._done(false)
                onActiveFocusChanged: if (!activeFocus && !save.activeFocus)
                    row._done(false)
            }

            IconButton {
                id: save

                visible: row.renaming
                label: "Save the name"
                symbol: "check"
                focusPolicy: Qt.NoFocus
                onClicked: row._done(true)
            }

            // Dots from the name to the number, as in any table of contents.
            Item {
                Layout.fillWidth: true
                Layout.minimumWidth: 16
                implicitHeight: 4
                visible: !row.renaming

                Text {
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: -7
                    width: parent.width
                    horizontalAlignment: Text.AlignRight
                    text: ".".repeat(120)
                    clip: true
                    color: Theme.edge
                    font.family: Theme.uiFamily
                    font.pixelSize: Theme.textS
                    font.letterSpacing: 4
                    Accessible.ignored: true
                }
            }

            Words {
                text: row.length
                color: Theme.soft
                wrapMode: Text.NoWrap
                font: Theme.numbers
                Accessible.ignored: true
            }

            CheckBox {
                on: row.included
                label: "Read " + row.name + " aloud"
                focusPolicy: Qt.NoFocus
                onChosen: on => row.wanted(on)
            }
        }

        // It appears where the mouse is; the keyboard has F2, and the menu says so.
        IconButton {
            x: -width - 2
            anchors.verticalCenter: parent.verticalCenter
            visible: row.hovered && !row.renaming
            small: true
            label: "Rename " + row.name
            symbol: "pencil"
            color: Theme.soft
            focusPolicy: Qt.NoFocus
            activeFocusOnTab: false
            onClicked: row._rename()
        }
    }

    ContextMenu {
        menu: choices
    }

    Menu {
        id: choices

        MenuItem {
            enabled: row.scripted
            symbol: "book-open"
            text: "Open the script"
            onTriggered: row.opened()
        }
        MenuItem {
            symbol: "pencil"
            text: "Rename…"
            keys: "F2"
            onTriggered: row._rename()
        }
        MenuItem {
            checkable: true
            checked: row.included
            text: "Read it aloud"
            onTriggered: row.wanted(!row.included)
        }
    }

    FocusRing {
        shown: row.visualFocus
        corner: 3
        distance: 3
    }
}
