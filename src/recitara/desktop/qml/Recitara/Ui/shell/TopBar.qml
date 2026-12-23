import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Bridge
import Recitara.Ui

// The head of every page that is not about one particular book.
RowLayout {
    id: bar

    required property Navigation navigation

    spacing: Theme.gap2

    T.Button {
        id: home

        implicitWidth: name.implicitWidth
        implicitHeight: name.implicitHeight
        Accessible.role: Accessible.Link
        Accessible.name: "Library"
        onClicked: bar.navigation.openLibrary()

        HoverHandler {
            cursorShape: bar.navigation.page === "library" ? Qt.ArrowCursor : Qt.PointingHandCursor
        }

        contentItem: Words {
            id: name

            text: "Recitara"
            font.family: Theme.titleFamily
            font.weight: Font.Bold
            font.pixelSize: Theme.sized(26)
            font.letterSpacing: -0.26
            Accessible.ignored: true
        }

        FocusRing {
            shown: home.visualFocus
        }
    }

    Item {
        Layout.fillWidth: true
    }

    Button {
        look: "quiet"
        symbol: "settings"
        text: "Settings"
        checked: bar.navigation.page === "settings"
        onClicked: bar.navigation.openSettings()
    }

    Button {
        visible: bar.navigation.page !== "new"
        look: "solid"
        symbol: "plus"
        text: "New audiobook"
        onClicked: bar.navigation.openNew()
    }
}
