import QtQuick
import Recitara.Ui

// The sign for how we know something: a quotation mark, "about equal", a pencil, a dash.
Item {
    id: sign

    // "documented", "inferred", "user" or "default"
    required property string basis
    property color color: Theme.soft

    readonly property bool quoted: basis === "documented"

    implicitWidth: quoted ? quote.implicitWidth : 12
    implicitHeight: 12
    Accessible.ignored: true

    Text {
        id: quote

        visible: sign.quoted
        // The mark hangs from the top of its line, far above the baseline.
        y: Math.round(-baselineOffset + font.pixelSize * 0.68)
        text: "”"
        color: sign.color
        font.family: Theme.titleFamily
        font.weight: Font.Black
        font.pixelSize: 20
        textFormat: Text.PlainText
        Accessible.ignored: true
    }

    Icon {
        visible: !sign.quoted
        name: ({
                inferred: "equal-approximately",
                user: "pencil-line",
                default: "minus"
            })[sign.basis] ?? ""
        size: 12
        thickness: 2.5
        color: sign.color
    }
}
