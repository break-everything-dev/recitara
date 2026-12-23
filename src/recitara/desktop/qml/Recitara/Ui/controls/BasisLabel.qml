import QtQuick
import Recitara.Bridge
import Recitara.Ui

// "From the book", "Inferred", "Your choice" or "Not stated", with its sign.
Row {
    id: label

    required property string basis

    spacing: 5

    BasisSign {
        anchors.verticalCenter: parent.verticalCenter
        // The quotation mark hangs high in its line; here it stands before words, not after them.
        anchors.verticalCenterOffset: label.basis === "documented" ? Theme.sized(3) : 0
        basis: label.basis
    }

    Words {
        text: Known.labels[label.basis] ?? ""
        font: Theme.small
        color: Theme.soft
        wrapMode: Text.NoWrap
    }
}
