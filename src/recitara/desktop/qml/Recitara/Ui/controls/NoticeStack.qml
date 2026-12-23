pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Short messages that confirm what just happened, in the bottom right corner.
ListView {
    id: stack

    required property Notices notices

    width: Math.min(480, parent.width - 2 * Theme.gap4)
    height: Math.min(contentHeight, parent.height - 2 * Theme.gap4)
    spacing: Theme.gap2
    interactive: false
    verticalLayoutDirection: ListView.BottomToTop
    model: notices.rows

    delegate: Item {
        id: line

        required property int key
        required property string text
        required property bool problem
        required property string action

        width: ListView.view?.width ?? 0
        height: card.height

        Rectangle {
            id: card

            anchors.right: parent.right
            width: Math.min(parent.width, words.implicitWidth + (button.visible ? button.implicitWidth : 0) + 40 + 3 * Theme.gap2 + Theme.gap4)
            height: Math.max(Theme.controlLarge, words.contentHeight + 2 * Theme.gap3)
            radius: line.problem ? 0 : Theme.round
            color: line.problem ? Theme.stopTint : Theme.notice
            Accessible.role: Accessible.AlertMessage
            Accessible.name: line.text

            Rectangle {
                visible: line.problem
                width: 4
                height: parent.height
                color: Theme.stop
            }

            HoverHandler {
                onHoveredChanged: stack.notices.hold(line.key, hovered)
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: Theme.gap4
                anchors.rightMargin: Theme.gap1
                spacing: Theme.gap2

                Words {
                    id: words

                    Layout.fillWidth: true
                    text: line.text
                    color: line.problem ? Theme.ink : Theme.noticeWords
                    Accessible.ignored: true
                }

                Link {
                    id: button

                    visible: line.action !== ""
                    text: line.action
                    font: Theme.strong
                    color: words.color
                    onClicked: stack.notices.act(line.key)
                }

                IconButton {
                    label: "Dismiss"
                    symbol: "x"
                    color: words.color
                    onClicked: stack.notices.dismiss(line.key)
                }
            }
        }
    }

    add: Transition {
        NumberAnimation {
            property: "opacity"
            from: 0
            to: 1
            duration: Theme.quick
        }
    }
    displaced: Transition {
        NumberAnimation {
            property: "y"
            duration: Theme.quick
        }
    }
}
