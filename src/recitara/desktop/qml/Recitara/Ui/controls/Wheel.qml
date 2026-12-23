import QtQuick
import Recitara.Ui

// Turns the wheel and the touchpad into scrolling, as desktop programs do: a click of the wheel
// goes three lines, smoothly; two fingers move the page exactly as far as they move.
// Put it into a Flickable or a ListView that has `interactive: false`.
WheelHandler {
    id: wheel

    required property Flickable view
    // Where the page is going; ahead of where it is while it moves.
    property real goal: view.contentY
    readonly property real step: 40 * Application.styleHints.wheelScrollLines

    signal scrolled

    function bounded(y: real): real {
        const top = view.originY - view.topMargin;
        const bottom = view.originY + view.contentHeight + view.bottomMargin - view.height;
        return Math.max(top, Math.min(y, Math.max(top, bottom)));
    }

    // Goes to a place, gliding unless motion is reduced.
    function glideTo(y: real) {
        goal = bounded(y);
        if (Math.abs(goal - view.contentY) < 1)
            return;
        glide.stop();
        glide.from = view.contentY;
        glide.to = goal;
        glide.start();
    }

    target: null
    acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
    onWheel: event => {
        const from = glide.running ? goal : view.contentY;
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
            glide.stop();
            view.contentY = to;
        } else {
            glideTo(to);
        }
    }

    readonly property NumberAnimation glide: NumberAnimation {
        target: wheel.view
        property: "contentY"
        duration: Theme.quick
        easing.type: Easing.OutCubic
    }
}
