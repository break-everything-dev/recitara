pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// One entry of the cast: name, part, and the voice in a sentence. The first of a group has its
// heading above it. Space plays the voice, Enter goes to the panel.
Column {
    id: entry

    required property int index
    required property string character
    required property string heading
    required property string name
    required property string aliases
    required property var phrases
    required property string more
    required property string lines
    required property real share
    required property int hue
    required property bool locked
    required property string role
    required property string track

    // What holds all entries, for the arrow keys.
    required property Item within
    required property int inset
    // One menu does for all of them.
    required property Menu menu
    property bool slim: false
    property bool open: false
    property bool reachable: false
    property string sound: "idle"

    readonly property bool narrator: role === "narrator"

    signal heard
    // Opened with the mouse, perhaps to know why something is so.
    signal shown(string attribute)
    // Opened with Enter: the keyboard goes along.
    signal entered
    signal arrived
    signal menuWanted

    function take() {
        row.forceActiveFocus(Qt.TabFocusReason);
    }

    Item {
        width: parent.width
        height: heading.y + heading.height + Theme.gap3
        visible: entry.heading !== ""

        Heading {
            id: heading

            x: entry.inset
            y: entry.slim ? Theme.gap4 : Theme.gap6
            width: parent.width - 2 * entry.inset
            text: entry.heading
            font: entry.slim ? Theme.smallStrong : Theme.name
        }
    }

    Rectangle {
        width: parent.width
        height: 1
        visible: !entry.narrator
        color: Theme.hair
    }

    ListRow {
        id: row

        width: parent.width
        within: entry.within
        label: entry.name
        current: entry.open
        ruled: false
        reachable: entry.reachable
        horizontalPadding: entry.slim ? Theme.gap2 : entry.inset
        verticalPadding: entry.slim ? Theme.gap1 : entry.role === "minor" || entry.role === "group" ? Theme.gap3 : Theme.gap4
        Accessible.description: entry.lines + ". Space plays the voice, Enter opens it."
        onClicked: entry.shown("")
        onArrived: entry.arrived()
        Keys.onReturnPressed: entry.entered()
        Keys.onEnterPressed: entry.entered()
        Keys.onSpacePressed: event => {
            if (!event.isAutoRepeat)
                entry.heard();
        }

        RowLayout {
            width: parent.width
            spacing: entry.slim ? Theme.gap2 : Theme.gap4

            PlayButton {
                Layout.alignment: Qt.AlignVCenter
                size: entry.slim ? "small" : "medium"
                what: "the voice of " + entry.name
                sound: entry.sound
                // Space does the same from the row, so that Tab need not stop here.
                activeFocusOnTab: false
                focusPolicy: Qt.NoFocus
                onClicked: entry.heard()
            }

            Column {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
                spacing: 2

                Row {
                    width: parent.width
                    spacing: Theme.gap2

                    VoiceName {
                        text: entry.name
                        hue: entry.hue
                        width: Math.min(implicitWidth, parent.width - (lock.visible ? lock.width + parent.spacing : 0))
                        font: entry.slim ? Theme.strong : entry.narrator ? Theme.heading : Theme.name
                    }

                    Icon {
                        id: lock

                        anchors.verticalCenter: parent.verticalCenter
                        visible: entry.locked
                        name: "lock"
                        size: 16
                        color: Theme.soft
                        Accessible.ignored: false
                        Accessible.role: Accessible.Graphic
                        Accessible.name: "Voice locked"
                    }
                }

                Words {
                    width: parent.width
                    visible: text !== "" && !entry.slim
                    text: entry.aliases
                    font: Theme.small
                    color: Theme.soft
                    // The panel has all of them; some people are called a dozen things.
                    maximumLineCount: 1
                    elide: Text.ElideRight
                }

                Loader {
                    width: parent.width
                    active: !entry.slim
                    visible: active
                    // Those out of sight may take their time, so that a cast of fifty opens at once.
                    asynchronous: entry.index > 7
                    sourceComponent: Phrases {
                        topPadding: 2
                        phrases: entry.phrases
                        more: entry.more
                        linked: true
                        onPicked: phrase => entry.shown(phrase.attribute)
                    }
                }
            }

            Column {
                Layout.preferredWidth: 104
                Layout.alignment: Qt.AlignTop
                visible: !entry.slim && !entry.narrator
                topPadding: 3
                spacing: Theme.gap1

                Words {
                    anchors.right: parent.right
                    text: entry.lines
                    font: Theme.small
                    color: Theme.soft
                    wrapMode: Text.NoWrap
                }

                Rectangle {
                    anchors.right: parent.right
                    width: Math.max(3, entry.share * parent.width)
                    height: 5
                    color: Theme.voiceEdge(entry.hue)
                }
            }
        }

        ContextMenu {
            // Around the row: as a part of its content it would keep it as high as it ever was.
            parent: row
            menu: entry.menu
            onOpening: entry.menuWanted()
        }
    }
}
