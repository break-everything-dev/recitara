import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// A part of the window that scrolls. Its content is one item, which gets `contentWidth`.
//
// The wheel, two fingers, Page Up and Down, Home and End all work; whatever gets the focus by
// the keyboard is brought into view.
Flickable {
    id: scroll

    default property alias content: holder.data
    // Room for the scroll bar, so that it lies next to the page and not on it.
    property alias bar: bar

    // Somebody scrolls: with the wheel, the bar or the keyboard. Whatever scrolls by itself, such as
    // text that follows a voice, should leave the page alone for a while.
    signal touched

    // Brings an item inside of the content into view, with a little air around it.
    function reveal(item: Item) {
        const top = item.mapToItem(contentItem, 0, 0).y - Theme.gap4;
        const bottom = top + item.height + 2 * Theme.gap4;
        if (bottom - top > height || top < contentY)
            wheel.glideTo(top);
        else if (bottom > contentY + height)
            wheel.glideTo(bottom - height);
    }

    // Glides to a place in the content.
    function goTo(top: real) {
        wheel.glideTo(top);
    }

    function toTop() {
        wheel.glide.stop();
        contentY = originY - topMargin;
    }

    function _holds(item: Item): bool {
        for (let at = item; at; at = at.parent) {
            if (at === holder)
                return true;
        }
        return false;
    }

    contentWidth: width
    contentHeight: holder.childrenRect.height + holder.childrenRect.y
    boundsBehavior: Flickable.StopAtBounds
    // The mouse selects and presses; only the wheel and the bar scroll.
    interactive: false
    clip: true

    Item {
        id: holder

        width: scroll.width
        height: Math.max(scroll.height, childrenRect.height)
    }

    Wheel {
        id: wheel

        view: scroll
        onScrolled: scroll.touched()
    }

    ScrollBar {
        id: bar

        parent: scroll
        anchors.top: parent?.top
        anchors.right: parent?.right
        anchors.bottom: parent?.bottom
        orientation: Qt.Vertical
        size: scroll.visibleArea.heightRatio
        position: scroll.visibleArea.yPosition
        active: scroll.moving || wheel.glide.running
        onPositionChanged: {
            if (!pressed)
                return;
            scroll.contentY = position * scroll.contentHeight;
            scroll.touched();
        }
    }

    Connections {
        target: scroll.Window.window

        function onActiveFocusItemChanged() {
            // What is clicked is in view already, and must not jump.
            const item = scroll.Window.activeFocusItem;
            const reason = (item as T.Control)?.focusReason ?? (item as T.TextField)?.focusReason;
            const byKeyboard = reason === Qt.TabFocusReason || reason === Qt.BacktabFocusReason;
            if (byKeyboard && scroll._holds(item))
                scroll.reveal(item);
        }
    }

    Keys.onPressed: event => {
        const page = height * 0.9;
        const goals = {
            [Qt.Key_PageDown]: contentY + page,
            [Qt.Key_PageUp]: contentY - page,
            [Qt.Key_Home]: originY,
            [Qt.Key_End]: contentHeight,
            [Qt.Key_Down]: contentY + wheel.step / 2,
            [Qt.Key_Up]: contentY - wheel.step / 2
        };
        if (event.key in goals) {
            wheel.glideTo(goals[event.key]);
            touched();
            event.accepted = true;
        }
    }
}
