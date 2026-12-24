pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Ui

// Words from the book in large type, in the highlighter of the voice that says them.
Item {
    id: spoken

    property string text: ""
    // The pen of the voice; below 0 for the narrator, who has none.
    property int hue: -1
    property int size: 28

    // Where every line of type has come to lie.
    property var _lines: []

    // Once the words have been laid out. Before that, the lines are those of the words before.
    function _settle() {
        _lines = words.laid;
    }

    implicitHeight: words.height

    Repeater {
        model: spoken.hue < 0 ? [] : spoken._lines

        Rectangle {
            required property var modelData

            x: modelData.x - 4
            y: modelData.y + modelData.height * 0.12
            width: modelData.width + 8
            height: modelData.height * 0.76
            color: Theme.voiceTint(spoken.hue)
        }
    }

    Text {
        id: words

        property var laid: []

        width: parent.width
        text: spoken.text
        color: Theme.ink
        font.family: Theme.bookFamily
        font.pixelSize: spoken.size
        lineHeight: 1.12
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        // It changes every few seconds; read out, it would drown the page.
        Accessible.ignored: true
        onLineLaidOut: line => {
            if (line.number === 0)
                laid = [];
            laid.push({
                x: line.x,
                y: line.y,
                width: line.implicitWidth,
                height: line.height
            });
            Qt.callLater(spoken._settle);
        }
        onTextChanged: surface.restart()

        NumberAnimation on opacity {
            id: surface

            from: 0.3
            to: 1
            duration: Theme.slow
            easing.type: Easing.OutQuad
        }
    }
}
