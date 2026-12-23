import QtQuick
import QtQuick.Shapes
import Recitara.Ui

// The outline of a place where something can be put.
Shape {
    id: frame

    property color color: Theme.edge

    preferredRendererType: Shape.CurveRenderer
    Accessible.ignored: true

    ShapePath {
        strokeColor: frame.color
        strokeWidth: 2
        strokeStyle: ShapePath.DashLine
        dashPattern: [3, 2]
        fillColor: "transparent"

        PathRectangle {
            x: 1
            y: 1
            width: frame.width - 2
            height: frame.height - 2
            radius: Theme.round
        }
    }
}
