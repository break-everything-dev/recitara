import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// Opens `menu` for whatever it lies in: with the right mouse button, or with the menu key or
// Shift+F10 while that has the focus.
Item {
    id: area

    required property T.Menu menu
    // The item whose keys count, if that is not the parent.
    property Item keysOf: parent

    signal opening

    anchors.fill: parent

    TapHandler {
        acceptedButtons: Qt.RightButton
        gesturePolicy: TapHandler.WithinBounds
        onTapped: eventPoint => {
            area.opening();
            area.menu.popup(area, eventPoint.position.x, eventPoint.position.y);
        }
    }

    Shortcut {
        enabled: area.keysOf?.activeFocus ?? false
        sequences: ["Menu", "Shift+F10"]
        onActivated: {
            area.opening();
            area.menu.popup(area, Theme.gap4, Math.min(area.height, 40));
        }
    }
}
