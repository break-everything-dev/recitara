import QtQuick
import Recitara.Ui

// A name marked with the highlighter pen of its voice.
Rectangle {
    id: name

    required property string text
    property int hue: -1
    property font font: Theme.name

    readonly property int side: hue < 0 ? 0 : Math.round(font.pixelSize * 0.3)

    implicitWidth: words.implicitWidth + 2 * side
    implicitHeight: words.implicitHeight
    color: Theme.voiceTint(hue)
    // The name is in line with what is below it; the mark sticks out.
    transform: Translate {
        x: -name.side
    }

    Heading {
        id: words

        x: name.side
        width: name.width - 2 * name.side
        text: name.text
        font: name.font
        tightness: 1.35
        Accessible.ignored: true
    }
}
