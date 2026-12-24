import QtQuick
import Recitara.Ui

// Finds something in what is on the page. Esc empties it.
TextField {
    symbol: "search"
    clearable: true
    editor.inputMethodHints: Qt.ImhNoPredictiveText
}
