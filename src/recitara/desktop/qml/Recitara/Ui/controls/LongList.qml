pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Ui

// A list inside of a Scroll that may have hundreds of rows. It makes those in view, and then a
// screen of them before and after, one in every pause; all others are only a place of the height
// they had, or of `guess`. The delegate is a LongListRow.
//
// A guess is never quite right. So whatever somebody is looking at stays where it is while rows
// above it are made, come, go or change their height.
Item {
    id: list

    required property Scroll view
    // How high a row is as a rule.
    required property real guess
    property alias model: rows.model
    property alias delegate: rows.delegate
    readonly property alias count: rows.count
    // The row that Tab stops at. It is made wherever it is, to be found.
    property int current: -1

    // The rows that are made, and those of them in view.
    property int first: 0
    property int last: -1
    property int topmost: 0
    property int lowest: -1
    // More of them are on their way.
    readonly property bool busy: last < _lastWanted || first > _firstWanted

    // Brings a row into view and answers with what is in it. It is made if need be.
    function reveal(index: int): Item {
        const row = rows.itemAt(index) as LongListRow;
        if (!row)
            return null;
        view.reveal(row);
        // What lies on the way has to have its real height, or we would not arrive.
        first = Math.min(index, first);
        last = Math.max(index, last);
        return row.item as Item;
    }

    // The row so many steps from the one that holds an item.
    function beside(item: Item, step: int): Item {
        const row = _rowOf(item);
        return row ? reveal(row.index + step) : null;
    }

    // Keeps a row at its height on the screen through what happens next, if it is in view.
    function hold(index: int) {
        if (index >= topmost && index <= lowest)
            _keep(rows.itemAt(index) as LongListRow);
    }

    // Where the row stands that somebody is looking at, from the upper edge of the view.
    property LongListRow _kept: null
    property real _height: 0
    property bool _settling: false

    function _rowOf(item: Item): LongListRow {
        for (let at = item; at; at = at.parent) {
            if (at instanceof LongListRow)
                return (at as LongListRow).within === list ? at as LongListRow : null;
        }
        return null;
    }

    function _top(): real {
        return mapToItem(view.contentItem, 0, 0).y;
    }

    function _keep(row: LongListRow) {
        _kept = row;
        _height = row ? _top() + row.y - view.contentY : 0;
    }

    // The first row in view that is as high as when it was placed. One that was only just made, or
    // has changed, is about to push away whatever comes after it.
    function _firm(): LongListRow {
        for (let i = topmost; i <= lowest; ++i) {
            const row = rows.itemAt(i) as LongListRow;
            if (row.known > 0 && Math.abs(row.known - row.height) < 0.01)
                return row;
        }
        return rows.itemAt(topmost) as LongListRow;
    }

    // The row at a height in the list, or the one next to it.
    function _at(y: real): int {
        let low = 0, high = count - 1;
        while (low < high) {
            const middle = Math.ceil((low + high) / 2);
            if ((rows.itemAt(middle) as LongListRow).y <= y)
                low = middle;
            else
                high = middle - 1;
        }
        return low;
    }

    // Finds out what is in view and makes it.
    function _look() {
        if (count === 0) {
            // Nobody knows where the next ones will be looked at.
            first = topmost = _firstWanted = 0;
            last = lowest = _lastWanted = -1;
        }
        if (rows.itemAt(count - 1) === null)
            return;
        const top = view.contentY - _top(), bottom = top + view.height;
        topmost = _at(top);
        lowest = _at(bottom);
        // While the head of the page is in view, that is what stays.
        if (!_settling)
            _keep(top > 0 ? _firm() : null);
        if (first > lowest || last < topmost) {
            // Somewhere else altogether; and never both ends at once, with all that lies between.
            last = -1;
            first = topmost;
            last = lowest;
        }
        // Those left behind stay longer than they have to: whoever scrolls back and forth would
        // have them made each time.
        const far = 1.5 * view.height;
        first = Math.max(_at(top - far), Math.min(first, topmost));
        last = Math.min(_at(bottom + far), Math.max(last, lowest));
        _firstWanted = _at(top - view.height);
        _lastWanted = _at(bottom + view.height);
    }

    property int _firstWanted: 0
    property int _lastWanted: -1

    Timer {
        interval: 15
        repeat: true
        running: list.busy
        onTriggered: {
            if (list.last < list._lastWanted)
                ++list.last;
            else
                --list.first;
        }
    }

    function _moved() {
        if (!_settling)
            _look();
    }

    // The rows have found their places, perhaps other ones than before.
    function _settle() {
        const toTheEnd = _kept && view.contentY + view.height >= view.contentHeight - 1;
        _settling = true;
        for (let i = first; i <= Math.min(last, count - 1); ++i) {
            // Not when they are made: Qt has not laid out yet what is in them.
            const row = rows.itemAt(i) as LongListRow;
            if (row)
                row.known = row.implicitHeight;
        }
        implicitHeight = column.implicitHeight;
        if (toTheEnd)
            view.shift(view.contentHeight - view.height - view.contentY);
        else if (_kept)
            view.shift(_top() + _kept.y - _height - view.contentY);
        view.revealAgain();
        const wanted = _rowOf(view.revealed);
        if (wanted)
            _keep(view.contentY > _top() ? wanted : null);
        _look();
        _settling = false;
    }

    height: implicitHeight
    onYChanged: _settle()
    onGuessChanged: {
        for (let i = 0; i < count; ++i)
            (rows.itemAt(i) as LongListRow).known = 0;
    }
    Accessible.role: Accessible.List

    Column {
        id: column

        width: parent.width
        onPositioningComplete: list._settle()

        Repeater {
            id: rows
        }
    }

    Connections {
        target: list.view

        function onContentYChanged() {
            list._moved();
        }

        function onHeightChanged() {
            list._moved();
        }
    }
}
