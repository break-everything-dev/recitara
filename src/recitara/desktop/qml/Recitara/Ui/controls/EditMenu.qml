pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Ui

// Cut, copy and paste with the right mouse button, in anything that can be typed into.
Item {
    id: area

    // A TextInput or a TextEdit; they have no common type that knows about the clipboard.
    required property var editor
    readonly property bool writable: !editor.readOnly
    // A key that is being typed must not leave its field.
    readonly property bool readable: (editor.echoMode ?? TextInput.Normal) === TextInput.Normal

    anchors.fill: parent

    TapHandler {
        acceptedButtons: Qt.RightButton
        onTapped: eventPoint => {
            area.editor.forceActiveFocus(Qt.MouseFocusReason);
            loader.active = true;
            (loader.item as Menu).popup(eventPoint.position.x, eventPoint.position.y);
        }
    }

    Loader {
        id: loader

        active: false
        sourceComponent: Menu {
            MenuItem {
                text: "Undo"
                keys: StandardKey.Undo
                visible: area.writable
                enabled: area.editor.canUndo
                onTriggered: area.editor.undo()
            }
            MenuItem {
                text: "Cut"
                keys: StandardKey.Cut
                visible: area.writable && area.readable
                enabled: area.editor.selectedText !== ""
                onTriggered: area.editor.cut()
            }
            MenuItem {
                text: "Copy"
                keys: StandardKey.Copy
                visible: area.readable
                enabled: area.editor.selectedText !== ""
                onTriggered: area.editor.copy()
            }
            MenuItem {
                text: "Paste"
                keys: StandardKey.Paste
                visible: area.writable
                enabled: area.editor.canPaste
                onTriggered: area.editor.paste()
            }
            MenuItem {
                text: "Select all"
                keys: StandardKey.SelectAll
                enabled: area.editor.length > 0
                onTriggered: area.editor.selectAll()
            }
        }
    }
}
