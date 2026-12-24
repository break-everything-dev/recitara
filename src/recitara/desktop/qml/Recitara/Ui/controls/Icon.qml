import QtQuick
import Recitara.Ui

// A symbol by its name in Icons.qml. Drawn as lines, so it is sharp at every size and scale.
// It says nothing to a screen reader: the words belong to whatever carries it.
Drawing {
    id: icon

    required property string name
    property real size: Theme.icon
    property color color: Theme.ink
    property bool filled: false

    implicitWidth: size
    implicitHeight: size
    width: size
    height: size
    visible: name !== ""
    Accessible.ignored: true

    path: Icons.paths[name] ?? ""
    // Every symbol is drawn on a square of 24 units.
    unit: size / 24
    thickness: 2
    stroke: color
    fill: filled ? color : "transparent"
    rounded: true
}
