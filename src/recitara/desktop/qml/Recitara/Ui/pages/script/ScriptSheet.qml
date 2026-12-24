pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Bridge
import Recitara.Ui

// The sheet of paper: names on the left, the text, and on the right what is heard around it. In
// a small window the right margin shrinks to signs, and an open note lies across the lower part.
FocusScope {
    id: sheet

    required property ScriptBridge bridge
    required property Navigation navigation
    required property Loudspeaker loudspeaker

    readonly property int side: width < 860 ? Theme.gap5 : Theme.gap6
    readonly property int paperWidth: Math.min(Theme.sized(1216), width - 2 * side)
    readonly property int inside: paperWidth - 2 * (roomy ? Theme.gap5 : Theme.gap4)
    // Whether there is a margin for whole notes.
    readonly property bool roomy: paperWidth >= Theme.sized(928)
    readonly property int namesWidth: Theme.sized(roomy ? 136 : 112)
    readonly property int notesWidth: roomy ? Math.max(256, Math.min(Theme.sized(304), inside - namesWidth - Theme.sized(560) - 2 * Theme.gap5)) : Theme.controlSmall
    readonly property int textWidth: Math.min(Theme.sized(560), inside - namesWidth - notesWidth - (roomy ? 2 : 1.5) * Theme.gap5)
    readonly property int textLeft: Math.round((width - namesWidth - textWidth - notesWidth - (roomy ? 2 : 1.5) * Theme.gap5) / 2) + namesWidth + Theme.gap5
    readonly property int notesLeft: textLeft + textWidth + (roomy ? Theme.gap5 : Theme.gap3)

    // What of the page can be seen, in the measure of the text.
    readonly property real viewTop: scroll.contentY - prose.y
    readonly property real uncovered: scroll.height - (docked.visible ? docked.height : 0)

    // Moves the page so that all of the open note can be seen, or at least its beginning.
    function _withNote(y: real): real {
        if (!beside.active)
            return y;
        return Math.min(Math.max(y, beside.y + beside.height + Theme.gap4 - scroll.height), beside.y - Theme.gap4);
    }

    // Whether the page is where it should be; until then its place is not worth remembering.
    property bool arrived: false

    function _arrive() {
        arrived = true;
        const y = _withNote(bridge.arrival(uncovered) + prose.y);
        scroll.contentY = Math.max(0, Math.min(y, scroll.contentHeight - scroll.height));
    }

    function _reveal(top: real, bottom: real) {
        const from = top + prose.y;
        const to = bottom + prose.y;
        scroll.goTo(_withNote(Math.min(from - Theme.gap7, (from + to - uncovered) / 2)));
    }

    function _revealNote() {
        const y = _withNote(scroll.contentY);
        if (y !== scroll.contentY)
            scroll.goTo(y);
    }

    function _fit() {
        bridge.margins.fit(namesWidth, roomy ? notesWidth : 0);
    }

    onNamesWidthChanged: _fit()
    onNotesWidthChanged: _fit()
    onViewTopChanged: bridge.margins.look(viewTop, scroll.height)
    Component.onCompleted: {
        _fit();
        bridge.margins.look(viewTop, scroll.height);
        arriving.start();
    }

    // Everything finds its place first. Timers and not Qt.callLater(), which would still call a
    // page that is gone by then.
    Timer {
        id: arriving

        interval: 0
        onTriggered: sheet._arrive()
    }

    Timer {
        id: revealing

        property real from
        property real to

        function show(top: real, bottom: real) {
            from = top;
            to = bottom;
            restart();
        }

        interval: 0
        onTriggered: sheet._reveal(from, to)
    }

    // A note knows its height a moment after it was made.
    Timer {
        id: settled

        interval: 40
        onTriggered: sheet._revealNote()
    }

    Connections {
        target: sheet.bridge

        function onArrived() {
            sheet.arrived = false;
            arriving.restart();
        }

        function onReveal(top: real, bottom: real) {
            revealing.show(top, bottom);
        }

        function onSpeakerWanted() {
            const note = (sheet.roomy ? beside.item : docked.note) as ScriptLineNote;
            note?.speaker.forceActiveFocus(Qt.TabFocusReason);
        }
    }

    Scroll {
        id: scroll

        anchors.fill: parent
        focus: true
        onContentYChanged: if (sheet.arrived)
            sheet.bridge.remember(contentY - prose.y)

        Item {
            width: scroll.width
            height: Math.max(prose.y + prose.height + 192, beside.active ? beside.y + beside.height + Theme.gap6 : 0, prose.y + (sheet.roomy ? sheet.bridge.margins.end : 0) + Theme.gap7, scroll.height) + (docked.visible ? docked.height - 144 : 0)

            Rectangle {
                x: Math.round((parent.width - width) / 2)
                width: sheet.paperWidth
                height: parent.height
                color: Theme.page
            }

            Item {
                x: sheet.textLeft - Theme.gap5 - sheet.namesWidth
                y: prose.y

                Repeater {
                    model: sheet.bridge.margins.names

                    ScriptName {
                        width: sheet.namesWidth
                        onClicked: sheet.bridge.choose(line)
                    }
                }
            }

            Prose {
                id: prose

                x: sheet.textLeft
                y: Theme.gap8
                width: sheet.textWidth
                focus: true
                text: sheet.bridge.text
                viewTop: sheet.viewTop
                viewHeight: scroll.height
                onPressed: line => sheet.bridge.choose(line)
                onReached: line => sheet.bridge.visit(line)
                onActed: sheet.bridge.edit()
                onNudged: by => scroll.contentY = Math.max(0, Math.min(scroll.contentY + by, scroll.contentHeight - scroll.height))
                onMenuWanted: (line, x, y) => {
                    if (line !== "" && !text.marked)
                        sheet.bridge.reach(line);
                    menu.popup(prose, x, y);
                }
                Keys.onPressed: event => sheet._key(event)

                Button {
                    readonly property var end: prose.text.markedEnd

                    x: Math.max(0, Math.min(end.x, prose.width - width))
                    y: end.y + Theme.gap2
                    visible: prose.text.marked
                    look: "solid"
                    size: "small"
                    symbol: "plus"
                    text: "Add a sound here"
                    focusPolicy: Qt.NoFocus
                    onClicked: sheet.bridge.newSound()
                }
            }

            Item {
                x: sheet.notesLeft
                y: prose.y

                Repeater {
                    model: sheet.roomy ? sheet.bridge.margins.notes : null

                    ScriptMarginNote {
                        width: sheet.notesWidth
                        loudspeaker: sheet.loudspeaker
                        onClicked: sheet.bridge.openNote(kind, subject)
                        onMeasured: (note, height) => sheet.bridge.margins.measured(note, height)
                        onSoundPressed: (sound, loop) => sheet.bridge.sounds.hear(sound, loop)
                    }
                }
            }

            Repeater {
                model: sheet.roomy ? null : sheet.bridge.margins.notes

                IconButton {
                    required property string subject
                    required property string kind
                    required property real signAt

                    x: sheet.notesLeft
                    y: prose.y + signAt
                    small: true
                    symbol: kind === "scene" ? "trees" : "audio-waveform"
                    color: Theme.soft
                    onClicked: sheet.bridge.openNote(kind, subject)
                }
            }

            Loader {
                id: beside

                x: sheet.notesLeft - Theme.gap2
                y: prose.y + sheet.bridge.note.top - 20
                width: sheet.notesWidth + Theme.gap2
                active: sheet.roomy && sheet.bridge.note.kind !== ""
                sourceComponent: sheet._noteFor(sheet.bridge.note.kind)
                onLoaded: settled.restart()
            }
        }
    }

    // Across the lower part of the window, where there is no margin for it.
    Item {
        id: docked

        readonly property Item note: lower.item as Item

        anchors.bottom: parent.bottom
        width: parent.width
        height: Math.min(lower.implicitHeight, Math.round(parent.height * 0.6))
        visible: !sheet.roomy && sheet.bridge.note.kind !== ""

        Rectangle {
            anchors.fill: parent
            color: Theme.page
        }

        Scroll {
            anchors.fill: parent
            anchors.topMargin: 3

            Loader {
                id: lower

                width: docked.width
                active: docked.visible
                sourceComponent: sheet._noteFor(sheet.bridge.note.kind)
                onLoaded: revealing.show(sheet.bridge.note.top, sheet.bridge.note.top + 40)
            }
        }

        Rectangle {
            width: parent.width
            height: 3
            color: Theme.ink
        }
    }

    function _noteFor(kind: string): Component {
        return ({
                line: lineNote,
                scene: sceneNote,
                cue: cueNote,
                new: newSoundNote
            })[kind] ?? null;
    }

    function _below(place: rect): real {
        return place.y + place.height;
    }

    function take() {
        prose.forceActiveFocus(Qt.OtherFocusReason);
    }

    function _closed() {
        bridge.closeNote();
        prose.forceActiveFocus(Qt.OtherFocusReason);
    }

    function _key(event: var) {
        if (event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))
            return;
        const actions = {
            [Qt.Key_Space]: () => bridge.hear(bridge.current),
            [Qt.Key_N]: () => bridge.stepToCheck(event.modifiers & Qt.ShiftModifier ? -1 : 1),
            [Qt.Key_Y]: () => bridge.confirm(),
            [Qt.Key_S]: () => bridge.newSound(),
            [Qt.Key_Escape]: () => bridge.leave()
        };
        const action = actions[event.key];
        if (action) {
            event.accepted = true;
            action();
        }
    }

    Shortcut {
        enabled: prose.activeFocus && sheet.bridge.current !== ""
        sequences: ["Menu", "Shift+F10"]
        onActivated: menu.popup(prose, Theme.gap5, sheet._below(prose.text.placeOf(prose.text.startOf(sheet.bridge.current))))
    }

    ScriptMenu {
        id: menu

        bridge: sheet.bridge
        navigation: sheet.navigation
    }

    Component {
        id: lineNote

        ScriptLineNote {
            docked: !sheet.roomy
            bridge: sheet.bridge
            navigation: sheet.navigation
            loudspeaker: sheet.loudspeaker
            onClosed: sheet._closed()
        }
    }

    Component {
        id: sceneNote

        ScriptSceneNote {
            docked: !sheet.roomy
            bridge: sheet.bridge
            navigation: sheet.navigation
            loudspeaker: sheet.loudspeaker
            onClosed: sheet._closed()
        }
    }

    Component {
        id: cueNote

        ScriptCueNote {
            docked: !sheet.roomy
            bridge: sheet.bridge
            navigation: sheet.navigation
            loudspeaker: sheet.loudspeaker
            onClosed: sheet._closed()
        }
    }

    Component {
        id: newSoundNote

        ScriptNewSoundNote {
            docked: !sheet.roomy
            bridge: sheet.bridge
            navigation: sheet.navigation
            loudspeaker: sheet.loudspeaker
            onClosed: sheet._closed()
        }
    }
}
