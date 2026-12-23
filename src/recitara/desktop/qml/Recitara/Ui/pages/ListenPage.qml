pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The player, the text that follows it, and what should be listened to with care.
FocusScope {
    id: page

    required property ListenBridge bridge
    required property Navigation navigation
    required property Loudspeaker loudspeaker

    readonly property int side: width < 1000 ? Theme.gap5 : Theme.gap6
    // Three columns, or the chapters in a list to pull down, or all below one another.
    readonly property bool wide: width >= Theme.sized(1030)
    readonly property bool narrow: width < Theme.sized(740)
    readonly property int leftWidth: wide ? Theme.sized(208) : 0
    readonly property int rightWidth: narrow ? 0 : Math.max(Theme.sized(272), Math.min(Theme.sized(336), Math.round(width * 0.27)))
    readonly property int sheetWidth: Math.min(672, width - 2 * side - (wide ? leftWidth + side : 0) - (narrow ? 0 : rightWidth + side))
    readonly property int start: Math.round((width - sheetWidth - (wide ? leftWidth + side : 0) - (narrow ? 0 : rightWidth + side)) / 2)

    Keys.onSpacePressed: bridge.playOrPause()
    Keys.onLeftPressed: bridge.skip(-1)
    Keys.onRightPressed: bridge.skip(1)
    Keys.onPressed: event => {
        const deeds = {
            [Qt.Key_M]: () => loudspeaker.toggleMuted(),
            [Qt.Key_N]: () => bridge.go(1),
            [Qt.Key_P]: () => bridge.go(-1),
            [Qt.Key_Plus]: () => bridge.changeRate(1),
            [Qt.Key_Minus]: () => bridge.changeRate(-1)
        };
        if (event.modifiers & ~(Qt.ShiftModifier | Qt.KeypadModifier) || !(event.key in deeds))
            return;
        deeds[event.key]();
        event.accepted = true;
    }

    Loaded {
        anchors.fill: parent
        of: page.bridge
        what: "the recording"

        Item {
            Loader {
                anchors.fill: parent
                active: page.bridge.silent
                sourceComponent: silence
            }

            Loader {
                anchors.fill: parent
                active: !page.bridge.silent
                focus: true
                sourceComponent: player
            }
        }
    }

    Component {
        id: silence

        Item {
            Empty {
                x: page.side
                y: page.side
                width: parent.width - 2 * page.side
                title: "Nothing to hear yet"
                text: "Every chapter can be played here as soon as it is recorded, while the others are still in the making."

                Button {
                    look: "solid"
                    size: "large"
                    text: "Go to the recording"
                    onClicked: page.navigation.openSection("make")
                }
            }
        }
    }

    Component {
        id: player

        FocusScope {
            // Space plays and pauses from the start, without a click into the page first.
            Component.onCompleted: transport.playButton.forceActiveFocus(Qt.OtherFocusReason)

            Scroll {
                id: scroll

                // When somebody scrolled last. The page is left alone for a while after that.
                property real touchedAt: 0

                // Brings a line of print to where it is comfortable to read.
                function show(place: rect) {
                    goTo(sheet.y + prose.y + place.y - height * 0.35);
                }

                function follow(place: rect) {
                    const y = sheet.y + prose.y + place.y - contentY;
                    if (Date.now() - touchedAt > 4000 && (y < height * 0.2 || y > height * 0.6))
                        show(place);
                }

                width: parent.width
                height: parent.height - transport.height
                onTouched: touchedAt = Date.now()

                Connections {
                    target: page.bridge.following

                    function onMoved_on(offset: int) {
                        scroll.follow(page.bridge.following.text.placeOf(offset));
                    }
                }

                Connections {
                    target: page.bridge

                    function onChapterChanged() {
                        scroll.touchedAt = 0;
                    }
                }

                Item {
                    id: content

                    width: scroll.width
                    height: sheet.y + sheet.height + Theme.gap6

                    ColumnLayout {
                        id: above

                        x: page.side
                        y: page.side
                        width: parent.width - 2 * page.side
                        spacing: Theme.gap5

                        TakeAway {
                            Layout.fillWidth: true
                            bridge: page.bridge.takeAway
                            onFormatWanted: page.navigation.openSection("make")
                        }

                        Select {
                            Layout.fillWidth: true
                            Layout.leftMargin: page.start - page.side
                            Layout.maximumWidth: page.sheetWidth
                            visible: !page.wide
                            label: "Chapter"
                            labelHidden: true
                            options: page.bridge.choices
                            value: page.bridge.chapter
                            onPicked: value => page.bridge.open(value)
                        }
                    }

                    Loader {
                        x: page.start
                        // It stays in view while the text goes by.
                        y: Math.max(sheet.y, scroll.contentY + page.side)
                        width: page.leftWidth
                        height: scroll.height - page.side - Math.max(0, sheet.y - scroll.contentY - page.side)
                        active: page.wide
                        sourceComponent: Scroll {
                            id: chapters

                            bar.visible: false

                            ListenChapters {
                                width: chapters.width
                                bridge: page.bridge
                                navigation: page.navigation
                            }
                        }
                    }

                    Rectangle {
                        id: sheet

                        readonly property int inset: width < 480 ? Theme.gap5 : Theme.gap7 + Theme.gap2

                        x: page.start + (page.wide ? page.leftWidth + page.side : 0)
                        y: above.y + above.height + page.side + (page.narrow ? checksBelow.height + Theme.gap5 : 0)
                        width: page.sheetWidth
                        height: Math.max(prose.y + prose.height + Theme.gap8, scroll.height * 0.6)
                        color: Theme.page

                        Loaded {
                            id: prose

                            x: sheet.inset
                            y: Theme.gap7
                            width: parent.width - 2 * sheet.inset
                            of: page.bridge.following
                            what: "the text"

                            Prose {
                                text: page.bridge.following.text
                                viewTop: scroll.contentY - sheet.y - prose.y
                                viewHeight: scroll.height
                                keepsFrame: false
                                onPressed: (line, offset) => page.bridge.following.playFrom(offset)
                                onReached: line => {
                                    text.mark(line);
                                    scroll.touched();
                                    scroll.show(text.placeOf(text.startOf(line)));
                                }
                                onActed: line => page.bridge.following.playFrom(text.startOf(line))
                                onNudged: by => scroll.contentY += by
                                onMenuWanted: (line, x, y) => {
                                    if (line === "")
                                        return;
                                    lineMenu.line = line;
                                    lineMenu.popup(this, x, y);
                                }

                                Menu {
                                    id: lineMenu

                                    property string line: ""

                                    MenuItem {
                                        enabled: page.bridge.following.playable
                                        symbol: "play"
                                        text: "Play from here"
                                        onTriggered: page.bridge.following.playFrom(page.bridge.following.text.startOf(lineMenu.line))
                                    }
                                    MenuItem {
                                        symbol: "pencil"
                                        text: "Change how it is said"
                                        onTriggered: page.bridge.checks.openLine(lineMenu.line)
                                    }
                                    MenuItem {
                                        enabled: page.bridge.checks.canRecord
                                        symbol: "mic"
                                        text: "Record this line again"
                                        onTriggered: page.bridge.checks.recordLine(lineMenu.line)
                                    }
                                }
                            }
                        }
                    }

                    Loader {
                        id: checksBelow

                        x: page.start
                        y: above.y + above.height + page.side
                        width: page.sheetWidth
                        active: page.narrow
                        sourceComponent: Disclosure {
                            label: page.bridge.checks.summary

                            ListenChecks {
                                Layout.fillWidth: true
                                titled: false
                                bridge: page.bridge.checks
                            }
                        }
                    }

                    Loader {
                        x: sheet.x + sheet.width + page.side
                        y: Math.max(sheet.y, scroll.contentY + page.side)
                        // Its scroll bar lies in the margin.
                        width: page.rightWidth + Theme.gap3
                        height: active ? scroll.height - page.side - Math.max(0, sheet.y - scroll.contentY - page.side) : 0
                        active: !page.narrow
                        sourceComponent: Scroll {
                            id: checks

                            Loaded {
                                width: page.rightWidth
                                of: page.bridge.checks
                                what: "the check"

                                ListenChecks {
                                    bridge: page.bridge.checks
                                }
                            }
                        }
                    }
                }
            }

            Rectangle {
                anchors.bottom: transport.top
                width: parent.width
                height: 48
                visible: page.bridge.outdated
                color: Theme.waitTint

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: Theme.gap6
                    anchors.rightMargin: Theme.gap6
                    spacing: Theme.gap4

                    Words {
                        Layout.fillWidth: true
                        text: "This chapter has been recorded again since."
                    }

                    Button {
                        size: "small"
                        look: "go"
                        text: "Hear the new recording"
                        onClicked: page.bridge.play()
                    }
                }
            }

            ListenTransport {
                id: transport

                anchors.bottom: parent.bottom
                width: parent.width
                bridge: page.bridge
                loudspeaker: page.loudspeaker
            }
        }
    }
}
