import QtQuick
import Recitara.Bridge
import Recitara.Ui

// A number behind a word. It follows the handle at once, and reports where it comes to rest:
// somebody who steps with the arrow keys means the last step, not each of them.
Slider {
    id: slider

    required property string attribute
    required property real amount
    required property VoiceBridge voice

    readonly property var range: voice.scaleOf(attribute)
    property real draft: amount
    property bool waiting: false

    function report() {
        rest.stop();
        if (!waiting)
            return;
        waiting = false;
        if (Math.abs(draft - amount) > step / 10)
            voice.setAttribute(attribute, draft);
    }

    label: "Change it to"
    from: range.least
    to: range.most
    step: range.step
    low: range.low
    high: range.high
    value: waiting ? draft : amount
    words: voice.amount(attribute, moving)
    onSettled: value => {
        draft = value;
        waiting = true;
        rest.restart();
    }
    // It can disappear before the pause is over.
    Component.onDestruction: report()

    readonly property Timer rest: Timer {
        interval: 600
        onTriggered: slider.report()
    }
}
