import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// A row that can be opened. Up and Down go from row to row. A list where Tab should not stop at
// every row makes only one of them `reachable`, as a rule the current one; a page that shows what
// the arrow keys lead to at once answers `arrived`. Content goes straight into it.
T.ItemDelegate {
    id: row

    required property string label
    property bool current: false
    property bool reachable: true
    // The hair line below; the last row of a list may do without.
    property bool ruled: true
    default property alias content: holder.data

    // An arrow key has led here.
    signal arrived

    function _go(step: int) {
        // Rows are neighbours in a Column or a ListView; anything else between them is skipped.
        const all = Array.from(parent.children).filter(item => item instanceof ListRow && item.visible && item.enabled).sort((a, b) => a.y - b.y);
        const next = all[all.indexOf(row) + step];
        if (next) {
            next.forceActiveFocus(Qt.TabFocusReason);
            (next as ListRow).arrived();
        }
    }

    implicitWidth: 200
    implicitHeight: holder.childrenRect.height + topPadding + bottomPadding
    horizontalPadding: Theme.gap3
    verticalPadding: Theme.gap3
    hoverEnabled: true
    focusPolicy: Qt.ClickFocus
    // Qt insists that whatever has the focus could have been reached.
    activeFocusOnTab: reachable || activeFocus
    Accessible.name: label
    Accessible.role: Accessible.ListItem
    Accessible.selected: current
    Keys.onUpPressed: _go(-1)
    Keys.onDownPressed: _go(1)
    Keys.onReturnPressed: clicked()
    Keys.onEnterPressed: clicked()

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    contentItem: Item {
        id: holder
    }

    background: Rectangle {
        color: row.current ? Theme.chosen : row.down || row.hovered ? Theme.hover : "transparent"

        Rectangle {
            visible: row.current
            width: 4
            height: parent.height
            color: Theme.solid
        }

        Rectangle {
            visible: row.ruled
            anchors.bottom: parent.bottom
            width: parent.width
            height: 1
            color: Theme.hair
        }
    }

    FocusRing {
        shown: row.visualFocus
        corner: 0
        distance: -4
    }
}
