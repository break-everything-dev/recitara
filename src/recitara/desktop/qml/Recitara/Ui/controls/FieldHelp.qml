import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// Below a field: one sentence of help, or what is wrong.
Words {
    property string hint: ""
    property string error: ""

    Layout.fillWidth: true
    visible: text !== ""
    text: error !== "" ? error : hint
    font: Theme.small
    lineHeight: 1.1
    color: error !== "" ? Theme.stop : Theme.soft
    Accessible.role: error !== "" ? Accessible.AlertMessage : Accessible.StaticText
}
