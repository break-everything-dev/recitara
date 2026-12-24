import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// A word of help next to the mouse. IconButton brings its own.
T.ToolTip {
    id: tip

    x: parent ? Math.round((parent.width - implicitWidth) / 2) : 0
    y: parent ? parent.height + Theme.gap1 : 0
    implicitWidth: Math.min(320, contentWidth + leftPadding + rightPadding)
    implicitHeight: contentHeight + topPadding + bottomPadding
    contentWidth: words.implicitWidth
    contentHeight: words.implicitHeight
    margins: Theme.gap2
    horizontalPadding: 10
    verticalPadding: 6
    delay: 600
    timeout: 8000
    closePolicy: T.Popup.CloseOnEscape | T.Popup.CloseOnPressOutsideParent | T.Popup.CloseOnReleaseOutsideParent

    contentItem: Words {
        id: words

        text: tip.text
        color: Theme.noticeWords
        font: Theme.small
    }

    background: Rectangle {
        color: Theme.notice
        radius: 4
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
