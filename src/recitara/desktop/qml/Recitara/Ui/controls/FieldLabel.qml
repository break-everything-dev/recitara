import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// Above a field: its name.
Words {
    Layout.fillWidth: true
    visible: text !== ""
    font: Theme.strong
    // The field itself has this name, so it would be read twice.
    Accessible.ignored: true
}
