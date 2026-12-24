pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Bridge
import Recitara.Ui

// One word of the list. Opened, it shows where it stands and why it is said like that.
ColumnLayout {
    id: entry

    required property UnusualWordsBridge bridge
    required property string word
    required property string said
    required property string basis
    required property string known
    required property bool doubtful
    required property string often

    readonly property bool opened: bridge.opened === word
    readonly property string track: bridge.track(word, "", true)

    Layout.fillWidth: true
    spacing: 0

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.gap3

        PlayButton {
            size: "small"
            what: entry.word + " in its sentence"
            sound: entry.bridge.loudspeaker.track === entry.track ? entry.bridge.loudspeaker.state : "idle"
            onClicked: entry.bridge.hear(entry.word, "", true)
        }

        T.Button {
            id: head

            Layout.fillWidth: true
            implicitHeight: Math.max(Theme.sized(52), implicitContentHeight + 2 * Theme.gap2)
            hoverEnabled: true
            Accessible.name: entry.word + ", said " + entry.said + ". " + (entry.doubtful ? "Doubtful, " : "") + entry.often
            Accessible.checkable: true
            Accessible.checked: entry.opened
            onClicked: entry.bridge.toggle(entry.word)

            HoverHandler {
                cursorShape: Qt.PointingHandCursor
            }

            contentItem: RowLayout {
                spacing: Theme.gap3

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.gap2
                    spacing: 2

                    Words {
                        Layout.fillWidth: true
                        text: entry.word
                        font: Theme.strong
                        wrapMode: Text.NoWrap
                        elide: Text.ElideRight
                        Accessible.ignored: true
                    }

                    Words {
                        Layout.fillWidth: true
                        text: entry.said
                        wrapMode: Text.NoWrap
                        elide: Text.ElideRight
                        Accessible.ignored: true
                    }
                }

                Badge {
                    visible: entry.doubtful
                    text: "Doubtful"
                    Accessible.ignored: true
                }

                ColumnLayout {
                    Layout.preferredWidth: Theme.sized(130)
                    spacing: 2

                    Row {
                        spacing: 5

                        BasisSign {
                            anchors.verticalCenter: parent.verticalCenter
                            basis: entry.basis
                        }

                        Words {
                            text: entry.known
                            font: Theme.small
                            color: Theme.soft
                            wrapMode: Text.NoWrap
                            Accessible.ignored: true
                        }
                    }

                    Words {
                        text: entry.often
                        font: Theme.small
                        color: Theme.soft
                        wrapMode: Text.NoWrap
                        Accessible.ignored: true
                    }
                }

                Icon {
                    Layout.rightMargin: Theme.gap2
                    name: "chevron-right"
                    color: Theme.soft
                    rotation: entry.opened ? 90 : 0
                }
            }

            background: Rectangle {
                color: head.hovered ? Theme.hover : "transparent"
            }

            FocusRing {
                shown: head.visualFocus
                corner: 0
                distance: -4
            }
        }
    }

    Loader {
        Layout.fillWidth: true
        Layout.leftMargin: 32 + Theme.gap3 + Theme.gap2
        Layout.rightMargin: Theme.gap2
        Layout.bottomMargin: active ? Theme.gap4 : 0
        active: entry.opened
        visible: active
        sourceComponent: UnusualWordForm {
            bridge: entry.bridge
            word: entry.word
            details: entry.bridge.details
        }
    }

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 1
        color: Theme.hair
    }
}
