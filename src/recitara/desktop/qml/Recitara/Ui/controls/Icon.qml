import QtQuick
import QtQuick.Shapes
import Recitara.Ui

// A symbol by its name in Icons.qml. Drawn as lines, so it is sharp at every size and scale.
// It says nothing to a screen reader: the words belong to whatever carries it.
Shape {
    id: icon

    required property string name
    property real size: Theme.icon
    property color color: Theme.ink
    property bool filled: false
    // On the 24-unit square every symbol is drawn on.
    property real thickness: 2

    implicitWidth: size
    implicitHeight: size
    width: size
    height: size
    preferredRendererType: Shape.CurveRenderer
    antialiasing: true
    visible: name !== ""
    Accessible.ignored: true

    ShapePath {
        strokeColor: icon.color
        strokeWidth: icon.thickness * icon.size / 24
        fillColor: icon.filled ? icon.color : "transparent"
        capStyle: ShapePath.RoundCap
        joinStyle: ShapePath.RoundJoin
        scale: Qt.size(icon.size / 24, icon.size / 24)

        PathSvg {
            path: Icons.paths[icon.name] ?? ""
        }
    }
}
