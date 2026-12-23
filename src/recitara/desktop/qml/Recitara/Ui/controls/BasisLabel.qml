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
        basis: label.basis
    }

    Words {
        text: Known.labels[label.basis] ?? ""
        font: Theme.small
        color: Theme.soft
        wrapMode: Text.NoWrap
    }
}
