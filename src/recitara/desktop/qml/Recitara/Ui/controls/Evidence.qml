pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Why we believe something: the quotation, the reasoning, or the plain truth. `quotes` is a list
// of { text, place }, e.g. "Chapter IV, line 312".
ColumnLayout {
    id: evidence

    required property string basis
    property string reason: ""
    property var quotes: []

    spacing: Theme.gap2

    Repeater {
        model: evidence.quotes

        ColumnLayout {
            id: quote

            required property var modelData

            Layout.fillWidth: true
            spacing: 2

            Words {
                Layout.fillWidth: true
                text: "“" + quote.modelData.text + "”"
                font.family: Theme.bookFamily
                font.pixelSize: 15
                font.italic: true
                lineHeight: Theme.bookLine
            }

            Words {
                Layout.fillWidth: true
                text: quote.modelData.place
                font: Theme.small
                color: Theme.soft
            }
        }
    }

    Paragraph {
        Layout.fillWidth: true
        visible: text !== ""
        text: evidence.reason !== "" ? evidence.reason : evidence.quotes.length === 0 ? (Known.meanings[evidence.basis] ?? "") : ""
        font: Theme.small
    }
}
