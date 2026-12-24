pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Bridge

// A chapter as a page of a book, with every voice in its own highlighter colour. Words can be
// marked and copied; every line of the script can be pressed, and reached with the arrow keys.
//
// Its height is that of the whole chapter. It knows nothing about scrolling: whatever it lies in
// says what part is in view (`viewTop` is measured from the top of the text), and only that is
// painted. The page decides what a press means, and which line is the current one.
FocusScope {
    id: prose

    required property ProseText text
    property real viewTop: 0
    property real viewHeight: 0
    // Whether the current line keeps its frame while the keyboard is somewhere else.
    property bool keepsFrame: true

    // The mouse or a screen reader pressed a line, at this place of Chapter.text.
    signal pressed(string line, int offset)
    // The keyboard came to a line. Make it the current one, and bring it into view.
    signal reached(string line)
    // Enter, on the current line.
    signal acted(string line)
    // The right mouse button; `line` is empty beside the words.
    signal menuWanted(string line, real x, real y)
    // Scroll on by this much: words are being marked beyond the edge of the window, or the column
    // has another width and the words that were in view have moved.
    signal nudged(real by)

    // `text` may be gone before we are, when a whole page is taken apart.
    function _look() {
        text?.look(viewTop, viewHeight);
    }

    function _fit() {
        text?.fit(Math.floor(width), Screen.devicePixelRatio);
    }

    function _frame() {
        text?.frame(keepsFrame || activeFocus);
    }

    function _step(by: int) {
        const next = text.neighbour(text.current, by);
        if (next !== "")
            reached(next);
    }

    function _act(event: KeyEvent) {
        event.accepted = text.current !== "";
        if (event.accepted)
            acted(text.current);
    }

    implicitHeight: text.height
    onViewTopChanged: _look()
    onViewHeightChanged: _look()
    onWidthChanged: _fit()
    onActiveFocusChanged: _frame()
    Screen.onDevicePixelRatioChanged: _fit()
    Keys.onUpPressed: _step(-1)
    Keys.onDownPressed: _step(1)
    Keys.onReturnPressed: event => _act(event)
    Keys.onEnterPressed: event => _act(event)
    Keys.onEscapePressed: event => {
        event.accepted = text.marked;
        text.clear();
    }
    Component.onCompleted: {
        _fit();
        _look();
        _frame();
    }
    Component.onDestruction: text?.point("")

    Connections {
        target: prose.text

        function onShifted(by: real) {
            following.by += by;
            following.start();
        }
    }

    // Once whatever we lie in knows how high we are now.
    Timer {
        id: following

        property real by: 0

        interval: 0
        onTriggered: {
            prose.nudged(by);
            by = 0;
        }
    }

    Shortcut {
        sequences: [StandardKey.Copy]
        enabled: prose.activeFocus
        onActivated: prose.text.copy()
    }

    Repeater {
        model: prose.text.strips

        Image {
            required property real at
            required property real tall
            required property string picture

            x: -prose.text.margin
            y: at
            width: prose.text.pictureWidth
            height: tall
            source: picture
            cache: false
            // Every dot of the picture is one of the screen.
            smooth: false
            Accessible.ignored: true
        }
    }

    // What the eye sees in the pictures, for the keyboard and for screen readers.
    Repeater {
        model: prose.text.lines

        Item {
            id: place

            required property int index
            required property string line
            required property real from_
            required property real at
            required property real wide
            required property real tall
            required property string words
            required property string about
            required property bool current

            function _take() {
                if (current && prose.activeFocus && !activeFocus)
                    forceActiveFocus(Qt.OtherFocusReason);
            }

            x: from_
            y: at
            width: wide
            height: tall
            focus: current
            activeFocusOnTab: current || (index === 0 && prose.text.current === "")
            onCurrentChanged: _take()
            Component.onCompleted: _take()
            onActiveFocusChanged: if (activeFocus && !current)
                prose.reached(line)
            Accessible.role: Accessible.Button
            Accessible.name: words
            Accessible.description: about
            Accessible.focusable: true
            Accessible.onPressAction: prose.pressed(line, prose.text.startOf(line))
        }
    }

    MouseArea {
        id: mouse

        property point began
        property bool marking: false
        property string over: ""
        property real lastWord: 0
        // Where the mouse is in the window, which stays true while the page moves under it.
        property real inView: 0

        function _far(x: real, y: real): bool {
            return Math.abs(x - began.x) + Math.abs(y - began.y) >= Application.styleHints.startDragDistance;
        }

        function _point(x: real, y: real) {
            over = prose.text.lineOf(prose.text.offsetAt(x, y));
            prose.text.point(over);
        }

        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        preventStealing: true
        cursorShape: over === "" ? Qt.ArrowCursor : Qt.PointingHandCursor

        onPressed: event => {
            prose.forceActiveFocus(Qt.MouseFocusReason);
            if (event.button === Qt.RightButton) {
                _point(event.x, event.y);
                prose.menuWanted(over, event.x, event.y);
                return;
            }
            const again = Date.now() - lastWord < Application.styleHints.mouseDoubleClickInterval;
            marking = again && !_far(event.x, event.y);
            lastWord = 0;
            began = Qt.point(event.x, event.y);
            if (marking)
                prose.text.markParagraph(event.x, event.y);
            else
                prose.text.press(event.x, event.y);
        }
        onPositionChanged: event => {
            if (!(event.buttons & Qt.LeftButton)) {
                _point(event.x, event.y);
                return;
            }
            inView = event.y - prose.viewTop;
            if (!marking && _far(event.x, event.y)) {
                marking = true;
                prose.text.point("");
            }
            if (marking)
                prose.text.drag(event.x, event.y);
        }
        onReleased: event => {
            const offset = prose.text.offsetAt(event.x, event.y);
            // The end of a stretch that was marked is no press on the line below the mouse.
            if (event.button === Qt.LeftButton && !marking && offset >= 0)
                prose.pressed(prose.text.lineOf(offset), offset);
        }
        onDoubleClicked: event => {
            marking = true;
            lastWord = Date.now();
            prose.text.markWord(event.x, event.y);
        }
        onExited: {
            over = "";
            prose.text.point("");
        }

        Timer {
            readonly property real beyond: mouse.inView < 0 ? mouse.inView : Math.max(0, mouse.inView - prose.viewHeight)

            running: mouse.pressed && mouse.marking && beyond !== 0
            interval: 30
            repeat: true
            onTriggered: {
                prose.nudged(Math.max(-60, Math.min(60, beyond / 2)));
                prose.text.drag(mouse.mouseX, prose.viewTop + mouse.inView);
            }
        }
    }
}
