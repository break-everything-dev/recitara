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
    // It lies on the desk and not on paper, so the open row is a piece of paper.
    property bool onDesk: false
    default property alias content: holder.data

    // An arrow key has led here.
    signal arrived

    // What holds all rows of the list, if they are not neighbours: each may lie in something else.
    property Item within: parent

    function _neighbour(step: int): ListRow {
        if (within instanceof LongList)
            return _rows((within as LongList).beside(row, step))[0] as ListRow;
        const top = item => item.mapToItem(within, 0, 0).y;
        const all = _rows(within).sort((a, b) => top(a) - top(b));
        return all[all.indexOf(row) + step] as ListRow;
    }

    function _go(step: int) {
        const next = _neighbour(step);
        if (next) {
            next.forceActiveFocus(Qt.TabFocusReason);
            next.arrived();
        }
    }

    function _rows(item: Item): list<Item> {
        if (!item)
            return [];
        if (item instanceof ListRow)
            return item.visible && item.enabled ? [item] : [];
        return Array.from(item.children).reduce((found, child) => found.concat(_rows(child)), []);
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
        color: row.current ? (row.onDesk ? Theme.page : Theme.chosen) : row.down || row.hovered ? Theme.hover : "transparent"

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
            color: row.onDesk ? Qt.alpha(Theme.ink, 0.14) : Theme.hair
        }
    }

    FocusRing {
        shown: row.visualFocus
        corner: 0
        distance: -4
    }
}
