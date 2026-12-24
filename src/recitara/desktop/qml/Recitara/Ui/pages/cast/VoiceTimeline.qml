pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Bridge
import Recitara.Ui

// The book as a line, and on it the stretches in which this voice sounds different.
ColumnLayout {
    id: part

    required property TimelineBridge timeline
    required property int hue

    readonly property bool changes: timeline.stretches.length > 1
    readonly property color pen: hue < 0 ? Theme.hair : Theme.voiceTint(hue)

    function _turn(by: int) {
        const count = timeline.stretches.length;
        timeline.turnTo((timeline.open + by + count) % count);
        (stretches.itemAt(timeline.open) as Item).forceActiveFocus(Qt.TabFocusReason);
    }

    spacing: Theme.gap1

    Flow {
        id: single

        Layout.fillWidth: true
        visible: !part.changes
        spacing: Theme.gap2

        Words {
            height: button.height
            verticalAlignment: Text.AlignVCenter
            text: "One voice from beginning to end."
            color: Theme.soft
            wrapMode: Text.NoWrap
        }

        Button {
            id: button

            size: "small"
            symbol: "plus"
            text: "Let it change during the book"
            onClicked: part.timeline.add()
        }
    }

    Heading {
        Layout.fillWidth: true
        Layout.bottomMargin: Theme.gap1
        visible: part.changes
        text: "During the book"
        font: Theme.title(Theme.sized(17))
    }

    Item {
        id: line

        Layout.fillWidth: true
        implicitHeight: 48
        visible: part.changes
        Accessible.role: Accessible.PageTabList
        Accessible.name: "How the voice changes during the book"

        Repeater {
            id: stretches

            model: part.timeline.stretches

            T.Button {
                id: stretch

                required property int index
                required property var modelData

                readonly property bool open: index === part.timeline.open
                readonly property color from: Theme.mix(Theme.page, part.pen, 0.35 + 0.6 * modelData.depth)
                readonly property color to: modelData.glides ? Theme.mix(Theme.page, part.pen, 0.35 + 0.6 * (index + 1) / (stretches.count - 1)) : from

                x: Math.round(modelData.start * line.width)
                z: open ? 1 : 0
                width: Math.round((modelData.start + modelData.width) * line.width) - x
                height: line.height
                leftPadding: Math.min(Theme.gap3, width / 8)
                rightPadding: leftPadding
                hoverEnabled: true
                focusPolicy: Qt.ClickFocus
                activeFocusOnTab: open || activeFocus
                Accessible.role: Accessible.PageTab
                Accessible.name: modelData.label
                Accessible.selected: open
                onClicked: part.timeline.turnTo(index)
                Keys.onLeftPressed: part._turn(-1)
                Keys.onRightPressed: part._turn(1)

                HoverHandler {
                    cursorShape: Qt.PointingHandCursor
                }

                contentItem: Words {
                    text: stretch.modelData.label
                    font: Theme.strong
                    verticalAlignment: Text.AlignVCenter
                    wrapMode: Text.NoWrap
                    elide: Text.ElideRight
                    Accessible.ignored: true
                }

                background: Rectangle {
                    border.width: stretch.open ? 2 : 1
                    border.color: stretch.open || stretch.hovered ? Theme.ink : part.hue < 0 ? Theme.edge : Theme.voiceEdge(part.hue)
                    // A gradual change shows as one colour running into the next.
                    gradient: Gradient {
                        orientation: Gradient.Horizontal

                        GradientStop {
                            position: 0
                            color: stretch.from
                        }
                        GradientStop {
                            position: 1
                            color: stretch.to
                        }
                    }
                }

                FocusRing {
                    shown: stretch.visualFocus
                    corner: 0
                    distance: 0
                }

                Tip {
                    text: stretch.modelData.label
                    visible: stretch.hovered && stretch.contentItem.implicitWidth > stretch.availableWidth
                }
            }
        }
    }

    Item {
        Layout.fillWidth: true
        implicitHeight: 6
        visible: part.changes
        Accessible.ignored: true

        Repeater {
            model: part.timeline.ticks

            Rectangle {
                required property real modelData

                x: Math.round(modelData * parent.width)
                width: 1.5
                height: 6
                color: Theme.edge
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        visible: part.changes

        Words {
            Layout.fillWidth: true
            text: "First page"
            font: Theme.small
            color: Theme.soft
        }

        Words {
            text: "Last page"
            font: Theme.small
            color: Theme.soft
        }
    }

    PhaseEditor {
        Layout.fillWidth: true
        Layout.topMargin: Theme.gap2
        visible: part.timeline.phase.label !== undefined
        timeline: part.timeline
    }

    Button {
        Layout.leftMargin: -10
        visible: part.changes
        size: "small"
        look: "quiet"
        symbol: "plus"
        text: "Add another change"
        onClicked: part.timeline.add()
    }
}
