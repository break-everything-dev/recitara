pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Shapes

// Whatever is drawn with lines and curves: one path, in the words of SVG.
//
// With a graphics driver it is a Shape of Qt's, sharp and cheap at every size. Without one Qt draws
// everything itself, and then it paints a Shape that has been scrolled out of view all the same, on
// top of whatever is there now: nothing of it may be seen, and Qt takes that for no limit at all.
// So there it is a picture, which `bridge/drawing.py` paints. A picture ends at the edges of the
// item, so nothing may be drawn outside of them.
Item {
    id: drawing

    required property string path
    property color stroke: "transparent"
    property color fill: "transparent"
    // How long a unit of the path is on the page. Everything else is measured in such units.
    property real unit: 1
    property real thickness: 1
    // Lengths of dashes and gaps, in thicknesses. Without any, the line is solid.
    property list<real> dashes
    property bool rounded: false

    readonly property bool there: path !== "" && width > 0 && height > 0

    Loader {
        anchors.fill: parent
        active: drawing.there
        sourceComponent: GraphicsInfo.api === GraphicsInfo.Software ? picture : shape
    }

    Component {
        id: shape

        Shape {
            preferredRendererType: Shape.CurveRenderer
            antialiasing: true

            ShapePath {
                strokeColor: drawing.stroke
                strokeWidth: drawing.stroke.a > 0 ? drawing.thickness * drawing.unit : -1
                strokeStyle: drawing.dashes.length > 0 ? ShapePath.DashLine : ShapePath.SolidLine
                dashPattern: drawing.dashes
                fillColor: drawing.fill
                capStyle: drawing.rounded ? ShapePath.RoundCap : ShapePath.FlatCap
                joinStyle: drawing.rounded ? ShapePath.RoundJoin : ShapePath.MiterJoin
                scale: Qt.size(drawing.unit, drawing.unit)

                PathSvg {
                    path: drawing.path
                }
            }
        }
    }

    Component {
        id: picture

        Image {
            source: drawing.there ? "image://drawing/" + encodeURIComponent(JSON.stringify({
                path: drawing.path,
                stroke: drawing.stroke.toString(),
                fill: drawing.fill.toString(),
                unit: drawing.unit,
                thickness: drawing.thickness,
                dashes: Array.from(drawing.dashes),
                rounded: drawing.rounded,
                width: drawing.width,
                height: drawing.height,
                ratio: Screen.devicePixelRatio
            })) : ""
        }
    }
}
