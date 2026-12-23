import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// Between two groups of a menu.
T.MenuSeparator {
    implicitWidth: 100
    implicitHeight: 9
    verticalPadding: 4

    contentItem: Rectangle {
        implicitHeight: 1
        color: Theme.hair
    }
}
