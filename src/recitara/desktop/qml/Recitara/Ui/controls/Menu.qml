import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// A menu of MenuItems and MenuLines. Open it with `popup()` at the mouse, or with
// `openUnder(item)` below a button.
T.Menu {
    id: control

    function openUnder(item: Item) {
        popup(item, 0, item.height + Theme.gap1);
    }

    // As wide as its widest line, whatever that turns out to be.
    implicitWidth: {
        let widest = 176;
        for (let i = 0; i < count; ++i)
            widest = Math.max(widest, itemAt(i)?.implicitWidth ?? 0);
        return Math.min(widest, 420) + leftPadding + rightPadding;
    }
    implicitHeight: contentHeight + topPadding + bottomPadding
    padding: Theme.gap1
    margins: Theme.gap2
    overlap: Theme.gap1
    delegate: MenuItem {}

    contentItem: ListView {
        implicitHeight: contentHeight
        model: control.contentModel
        currentIndex: control.currentIndex
        interactive: contentHeight > height
        boundsBehavior: Flickable.StopAtBounds
        clip: true
    }

    background: Rectangle {
        radius: Theme.round
        color: Theme.page
        border.width: 1
        border.color: Theme.edge
    }

    enter: Transition {
        NumberAnimation {
            property: "opacity"
            from: 0
            to: 1
            duration: Theme.quick
        }
    }
}
