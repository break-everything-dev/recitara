import QtQuick
import Recitara.Ui

// A title. `level` 1 is the page, 2 a part of it.
//
// Its lines are as tight as a title needs, and its height is exactly that of its lines. Text alone
// would keep the generous line of the font and leave uneven gaps around every title.
Item {
    id: heading

    property int level: 2
    property alias text: words.text
    property alias color: words.color
    readonly property alias contentWidth: words.contentWidth
    property alias elide: words.elide
    property alias maximumLineCount: words.maximumLineCount
    property alias horizontalAlignment: words.horizontalAlignment
    property font font: level === 1 ? Theme.pageTitle : Theme.name
    // Distance from line to line, in parts of the size of the letters.
    property real tightness: 1.15

    readonly property int step: Math.round(font.pixelSize * tightness)

    implicitWidth: words.implicitWidth
    implicitHeight: words.lineCount * step
    baselineOffset: Math.round((step + metrics.ascent - metrics.descent) / 2)
    Accessible.role: Accessible.Heading
    Accessible.name: text

    Text {
        id: words

        y: heading.baselineOffset - baselineOffset
        width: heading.width
        color: Theme.ink
        font: heading.font
        lineHeight: heading.step
        lineHeightMode: Text.FixedHeight
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        Accessible.ignored: true
    }

    FontMetrics {
        id: metrics

        font: heading.font
    }
}
