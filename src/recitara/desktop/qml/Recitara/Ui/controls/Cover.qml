import QtQuick
import Recitara.Ui

// The cover of a book, or one made of its title: book cloth, and a punctuation mark, which is how
// print tells a voice what to do. Decorative: say the title nearby. `binding` comes from
// model/cover.py by way of bridge/books.py.
Item {
    id: cover

    required property var binding
    property string author: ""
    // The picture, if the book has one.
    property url picture: ""

    // As small as a stamp, a cover is known by its cloth and its mark.
    readonly property bool stamp: width < 80
    // The sizes in the model are per cent of the width between the margins.
    readonly property real unit: width * 0.0084

    implicitWidth: 188
    implicitHeight: width * 1.5
    height: implicitHeight
    Accessible.ignored: true

    Image {
        id: image

        anchors.fill: parent
        source: cover.picture
        visible: status === Image.Ready
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        sourceSize.width: Math.ceil(cover.width * Screen.devicePixelRatio)
        smooth: true
        mipmap: true
    }

    Rectangle {
        anchors.fill: parent
        visible: !image.visible
        color: cover.binding.ground
        topRightRadius: 3
        bottomRightRadius: 3
        clip: true

        // The groove where the cloth folds over the board.
        Rectangle {
            x: Math.round(cover.width * 0.04)
            width: Math.max(1, Math.round(cover.width * 0.01))
            height: parent.height
            color: "#38000000"
        }

        Text {
            id: mark

            readonly property real size: cover.binding.size * cover.unit
            readonly property real usual: parent.height - cover.binding.bottom * cover.unit - size / 2 + (metrics.ascent - metrics.descent) / 2 - baselineOffset
            // A long title pushes the mark down, so that it never lies on the author's name.
            readonly property real highest: printed.y + printed.height + 5 * cover.unit - baselineOffset - ink.tightBoundingRect.y

            // The numbers in the model place a box as high as the letter is large, whose middle
            // is halfway between the top of the tallest and the foot of the lowest letters.
            anchors.right: parent.right
            anchors.rightMargin: cover.binding.right * cover.unit
            y: cover.stamp ? usual : Math.max(usual, highest)
            text: cover.binding.mark
            color: cover.binding.second
            font.family: Theme.titleFamily
            font.weight: Font.Black
            font.pixelSize: Math.max(1, Math.round(size))
            textFormat: Text.PlainText
            Accessible.ignored: true

            FontMetrics {
                id: metrics

                font: mark.font
            }

            TextMetrics {
                id: ink

                font: mark.font
                text: mark.text
            }
        }

        Column {
            id: printed

            visible: !cover.stamp
            x: Math.round(cover.width * 0.08 + 3 * cover.unit)
            y: Math.round(cover.width * 0.09)
            width: Math.ceil(parent.width - x - cover.width * 0.07)

            Heading {
                readonly property int size: Math.max(1, Math.round(cover.binding.titleSize * cover.unit))

                width: parent.width
                text: cover.binding.title
                color: Theme.clothWords
                tightness: 1.04
                font: Qt.font({
                    family: Theme.titleFamily,
                    weight: Font.Bold,
                    pixelSize: size,
                    letterSpacing: -0.012 * size
                })
                Accessible.ignored: true
            }

            Item {
                visible: subtitle.visible
                width: 1
                height: 2.5 * cover.unit
            }

            Text {
                id: subtitle

                width: parent.width
                visible: text !== ""
                text: cover.binding.subtitle
                color: Theme.clothWords
                font.family: Theme.titleFamily
                font.weight: Font.Medium
                font.pixelSize: Math.max(9, Math.round(5.4 * cover.unit))
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
                Accessible.ignored: true
            }

            Item {
                visible: author.visible
                width: 1
                height: 3.5 * cover.unit
            }

            Text {
                id: author

                width: parent.width
                visible: text !== ""
                text: cover.author
                color: cover.binding.second
                font.family: Theme.uiFamily
                font.weight: Font.DemiBold
                font.pixelSize: Math.max(11, Math.round(6 * cover.unit))
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
                Accessible.ignored: true
            }
        }
    }
}
