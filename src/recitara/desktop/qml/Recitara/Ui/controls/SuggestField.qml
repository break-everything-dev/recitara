pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Ui

// A line to fill in that knows some good answers and takes any other. The arrow on the right, or
// Down, shows them.
TextField {
    id: field

    property var suggestions: []

    signal suggested(string text)

    function show() {
        if (suggestions.length === 0)
            return;
        menu.popup(editor, 0, editor.height + Theme.gap1);
        menu.currentIndex = Math.max(0, suggestions.indexOf(text));
    }

    editor.rightPadding: suggestions.length > 0 ? Theme.control : Theme.gap3
    Keys.onDownPressed: show()

    IconButton {
        parent: field.editor
        anchors.right: parent?.right
        anchors.rightMargin: 4
        anchors.verticalCenter: parent?.verticalCenter
        visible: field.suggestions.length > 0
        small: true
        label: "Show suggestions"
        symbol: "chevron-down"
        color: Theme.soft
        focusPolicy: Qt.NoFocus
        onClicked: field.show()
    }

    Menu {
        id: menu

        implicitHeight: Math.min(contentHeight + topPadding + bottomPadding, 380)

        Repeater {
            model: field.suggestions

            MenuItem {
                required property string modelData

                text: modelData
                checkable: true
                checked: modelData === field.text
                onTriggered: {
                    field.text = modelData;
                    field.suggested(modelData);
                }
            }
        }
    }
}
