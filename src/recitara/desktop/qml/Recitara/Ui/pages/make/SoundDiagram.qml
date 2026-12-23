import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import Recitara.Ui

// Shows what the two sliders do: the sound swells at its word and settles again.
Rectangle {
    id: diagram

    // Levels from 0 to 1: during a scene, and where the text mentions the sound.
    required property real bed
    required property real cue

    readonly property int tallest: 72
    readonly property int base: 88

    // Loudness as we hear it grows more slowly than the numbers do.
    function heightOf(level: real): real {
        return tallest * Math.sqrt(level);
    }

    implicitHeight: column.implicitHeight + 2 * Theme.gap4
    color: Theme.well
    Accessible.role: Accessible.Graphic
    Accessible.name: "The leaves are heard softly during the scene, and louder where the text names them."

    ColumnLayout {
        id: column

        x: Theme.gap4
        y: Theme.gap4
        width: parent.width - 2 * Theme.gap4
        spacing: Theme.gap2

        // The words that name the sound stand above its swell.
        Item {
            id: line

            readonly property real middle: width * 0.505

            Layout.fillWidth: true
            implicitHeight: swell.implicitHeight + 8
            clip: true

            Words {
                x: swell.x - implicitWidth - 5
                text: "It was a lovely evening, and"
                font: swell.font
                color: Theme.soft
                wrapMode: Text.NoWrap
                Accessible.ignored: true
            }

            Words {
                id: swell

                x: line.middle - implicitWidth / 2
                text: "the leaves rustled"
                font.family: Theme.bookFamily
                font.pixelSize: line.width < Theme.sized(440) ? Theme.sized(14) : Theme.sized(17)
                font.weight: Font.Normal
                wrapMode: Text.NoWrap
                Accessible.ignored: true
            }

            Words {
                x: swell.x + swell.implicitWidth + 5
                text: "as they went by."
                font: swell.font
                color: Theme.soft
                wrapMode: Text.NoWrap
                Accessible.ignored: true
            }

            Shape {
                x: swell.x
                y: swell.baselineOffset + 5
                width: swell.implicitWidth
                height: 5
                preferredRendererType: Shape.CurveRenderer

                ShapePath {
                    strokeColor: Theme.ink
                    strokeWidth: 1.5
                    fillColor: "transparent"
                    capStyle: ShapePath.RoundCap

                    PathPolyline {
                        path: Array.from({
                            length: Math.ceil(swell.implicitWidth)
                        }, (_, x) => Qt.point(x, 2 + 1.6 * Math.sin(x * Math.PI / 4)))
                    }
                }
            }
        }

        Shape {
            id: curve

            readonly property real low: diagram.base - diagram.heightOf(diagram.bed)
            readonly property real high: diagram.base - diagram.heightOf(diagram.cue)

            Layout.fillWidth: true
            implicitHeight: diagram.base
            preferredRendererType: Shape.CurveRenderer

            ShapePath {
                strokeWidth: -1
                fillColor: Theme.sound
                startX: 0
                startY: diagram.base

                PathLine {
                    x: 0
                    y: curve.low
                }
                PathLine {
                    x: curve.width * 0.358
                    y: curve.low
                }
                PathCubic {
                    control1X: curve.width * 0.433
                    control1Y: curve.low
                    control2X: curve.width * 0.425
                    control2Y: curve.high
                    x: curve.width * 0.5
                    y: curve.high
                }
                PathLine {
                    x: curve.width * 0.575
                    y: curve.high
                }
                PathCubic {
                    control1X: curve.width * 0.675
                    control1Y: curve.high
                    control2X: curve.width * 0.667
                    control2Y: curve.low
                    x: curve.width * 0.783
                    y: curve.low
                }
                PathLine {
                    x: curve.width
                    y: curve.low
                }
                PathLine {
                    x: curve.width
                    y: diagram.base
                }
            }

            // The voice: always as loud, and always above.
            Rectangle {
                y: diagram.base - diagram.tallest
                width: parent.width
                height: 2
                color: Theme.ink
            }
        }

        Flow {
            Layout.fillWidth: true
            spacing: Theme.gap5

            Row {
                spacing: Theme.gap2

                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 16
                    height: 2
                    color: Theme.ink
                }

                Words {
                    text: "Voice"
                    font: Theme.small
                    color: Theme.soft
                    Accessible.ignored: true
                }
            }

            Row {
                spacing: Theme.gap2

                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 16
                    height: 12
                    color: Theme.sound
                }

                Words {
                    text: "Leaves, louder where the text names them"
                    font: Theme.small
                    color: Theme.soft
                    Accessible.ignored: true
                }
            }
        }
    }
}
