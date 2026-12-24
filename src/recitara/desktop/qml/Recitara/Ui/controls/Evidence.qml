pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Why we believe something: the quotation, the reasoning, or the plain truth. `quotes` is a list
// of { text, place }, e.g. "Chapter IV, line 312". With `linked` the places can be opened, and
// `opened` says which quotation it was.
ColumnLayout {
    id: evidence

    required property string basis
    property string reason: ""
    property var quotes: []
    property bool linked: false

    signal opened(var quote)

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
                font.pixelSize: Theme.sized(15)
                font.italic: true
                lineHeight: Theme.bookLine
            }

            Link {
                Layout.fillWidth: true
                Layout.maximumWidth: implicitWidth
                visible: evidence.linked
                text: quote.modelData.place
                font: Theme.small
                color: Theme.soft
                onClicked: evidence.opened(quote.modelData)
            }

            Words {
                Layout.fillWidth: true
                visible: !evidence.linked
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
