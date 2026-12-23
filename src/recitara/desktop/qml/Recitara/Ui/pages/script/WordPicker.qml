pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// Choose words with one press each, for the keyboard: the first, then the last.
ColumnLayout {
    id: picker

    // A list of { start, end, text }, as places in the chapter.
    property var words: []

    property int start: -1
    property int end: -1
    readonly property bool single: words.some(word => word.start === start && word.end === end)

    function _press(word: var) {
        const from = single ? Math.min(start, word.start) : word.start;
        const to = single ? Math.max(end, word.end) : word.end;
        start = from;
        end = to;
    }

    spacing: Theme.gap2
    onWordsChanged: start = end = -1

    Words {
        Layout.fillWidth: true
        text: "At which words? Press the first, then the last. Otherwise it starts with the line."
        font: Theme.small
        lineHeight: 1.1
        color: Theme.soft
    }

    Scroll {
        id: scroll

        Layout.fillWidth: true
        implicitHeight: Math.min(144, flow.implicitHeight + 6)

        Flow {
            id: flow

            y: 3
            x: 3
            width: scroll.width - 18

            Repeater {
                id: all

                model: picker.words

                T.Button {
                    id: word

                    required property int index
                    required property var modelData
                    readonly property bool chosen: picker.start >= 0 && modelData.start >= picker.start && modelData.end <= picker.end

                    implicitWidth: implicitContentWidth + leftPadding + rightPadding
                    implicitHeight: Theme.sized(28)
                    horizontalPadding: 3
                    hoverEnabled: true
                    activeFocusOnTab: index === 0
                    text: modelData.text
                    font: Theme.bookSmall
                    Accessible.checkable: true
                    Accessible.checked: chosen
                    onClicked: picker._press(modelData)
                    Keys.onLeftPressed: (all.itemAt(index - 1) as Item)?.forceActiveFocus(Qt.TabFocusReason)
                    Keys.onRightPressed: (all.itemAt(index + 1) as Item)?.forceActiveFocus(Qt.TabFocusReason)

                    contentItem: Words {
                        text: word.text
                        font: word.font
                        verticalAlignment: Text.AlignVCenter
                        wrapMode: Text.NoWrap
                        Accessible.ignored: true
                    }

                    background: Rectangle {
                        radius: 3
                        color: word.chosen ? Theme.selection : word.hovered ? Theme.veil : "transparent"
                    }

                    FocusRing {
                        shown: word.visualFocus
                        corner: 3
                        distance: -2
                    }
                }
            }
        }
    }
}
