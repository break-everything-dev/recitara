import QtQuick
import Recitara.Ui

// Turns the wheel and the touchpad into scrolling, as desktop programs do: a click of the wheel
// goes three lines, smoothly; two fingers move the page exactly as far as they move.
// Put it into a Flickable or a ListView that has `interactive: false`.
WheelHandler {
    id: wheel

    required property Flickable view
    // Where the page is going; ahead of where it is while it moves.
    readonly property real goal: view.contentY + _left
    readonly property real step: 40 * Application.styleHints.wheelScrollLines

    signal scrolled

    function bounded(y: real): real {
        const top = view.originY - view.topMargin;
        const bottom = view.originY + view.contentHeight + view.bottomMargin - view.height;
        return Math.max(top, Math.min(y, Math.max(top, bottom)));
    }

    // Goes to a place, gliding unless motion is reduced. Nobody can follow a long way with the
    // eye, and all that lies along it would have to be made: most of it is left out.
    function glideTo(y: real) {
        const to = bounded(y), way = to - view.contentY, most = 2 * view.height;
        stop();
        if (Math.abs(way) > 2 * most)
            view.contentY = to - Math.sign(way) * most;
        _left = _before = to - view.contentY;
        if (Math.abs(_left) < 1)
            stop();
        else
            glide.restart();
    }

    function stop() {
        glide.stop();
        _left = _before = 0;
    }

    // What remains of the way. Only this is animated, and the page goes along: so it may be
    // shifted meanwhile, when something above the view turns out higher than was thought.
    property real _left: 0
    property real _before: 0

    on_LeftChanged: {
        const step = _before - _left;
        _before = _left;
        if (step !== 0)
            view.contentY += step;
    }

    target: null
    acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
    onWheel: event => {
        const from = goal;
        // Alt and a wheel, or a wheel that tilts, mean sideways.
        if (event.angleDelta.y === 0 && event.pixelDelta.y === 0) {
            event.accepted = false;
            return;
        }
        const exact = event.pixelDelta.y !== 0 && event.device.type === PointerDevice.TouchPad;
        const to = bounded(from - (exact ? event.pixelDelta.y : event.angleDelta.y / 120 * step));
        // At the end, whatever is around this view may go on.
        event.accepted = to !== from || glide.running;
        if (event.accepted)
            scrolled();
        if (exact) {
            stop();
            view.contentY = to;
        } else {
            glideTo(to);
        }
    }

    readonly property NumberAnimation glide: NumberAnimation {
        target: wheel
        property: "_left"
        to: 0
        duration: Theme.quick
        easing.type: Easing.OutCubic
    }
}
