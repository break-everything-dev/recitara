pragma Singleton
import QtQuick
import Recitara.Bridge

// Every colour, font, size and duration of the window. Controls and pages use nothing else.
// The colours are worked out in model/palette.py, where contrast is tested.
QtObject {
    id: theme

    // ---- colours ----
    readonly property color ink: Appearance.colours.ink
    readonly property color soft: Appearance.colours.soft
    readonly property color page: Appearance.colours.page
    readonly property color well: Appearance.colours.well
    readonly property color desk: Appearance.colours.desk
    readonly property color edge: Appearance.colours.edge       // around things you can use
    readonly property color hair: Appearance.colours.hair       // between things
    readonly property color faint: Appearance.colours.faint     // the empty part of a gauge
    readonly property color mark: Appearance.colours.mark       // underlines that say how we know

    // Cue lights: green makes a sound or sets work going, amber needs you, red went wrong.
    readonly property color go: Appearance.colours.go
    readonly property color goHover: Appearance.colours.goHover
    readonly property color goWords: Appearance.colours.goWords
    readonly property color goTint: Appearance.colours.goTint
    readonly property color wait: Appearance.colours.wait
    readonly property color waitTint: Appearance.colours.waitTint
    readonly property color stop: Appearance.colours.stop
    readonly property color stopTint: Appearance.colours.stopTint

    // The main action of a page that is no cue, and whatever is switched on.
    readonly property color solid: Appearance.colours.solid
    readonly property color solidHover: Appearance.colours.solidHover
    readonly property color solidWords: Appearance.colours.solidWords

    readonly property color veil: Appearance.colours.veil       // a quiet button under the mouse
    readonly property color press: Appearance.colours.press
    readonly property color hover: Appearance.colours.hover     // a row under the mouse
    readonly property color chosen: Appearance.colours.chosen   // the row that is open
    readonly property color focus: Appearance.colours.focus
    readonly property color selection: Appearance.colours.selection
    readonly property color heard: Appearance.colours.heard     // words that are being spoken
    readonly property color sound: Appearance.colours.sound     // what is heard behind the voices
    readonly property color notice: Appearance.colours.notice
    readonly property color noticeWords: Appearance.colours.noticeWords
    readonly property color shade: Appearance.colours.shade     // behind a dialog

    // The binding of the open book.
    readonly property color cloth: Appearance.colours.cloth
    readonly property color clothSecond: Appearance.colours.clothSecond
    readonly property color clothHover: Appearance.colours.clothHover
    readonly property color clothWords: Appearance.colours.clothWords
    readonly property color clothSoft: Appearance.colours.clothSoft

    // The highlighter pen of a voice. The narrator has none: hue < 0. All pens are kept here,
    // because fetching them from Python for every line of a script would take too long.
    readonly property var pens: Appearance.voices
    function voiceTint(hue: int): color {
        return hue < 0 ? "transparent" : pens[hue].tint;
    }
    function voiceInk(hue: int): color {
        return hue < 0 ? ink : pens[hue].ink;
    }
    function voiceEdge(hue: int): color {
        return hue < 0 ? edge : pens[hue].edge;
    }

    // A colour between two others; `share` is how much of the second there is in it.
    function mix(one: color, other: color, share: real): color {
        const part = (a, b) => a + (b - a) * share;
        return Qt.rgba(part(one.r, other.r), part(one.g, other.g), part(one.b, other.b), 1);
    }

    // ---- type ----
    // Titles and names; the interface; and only for words from the book itself.
    readonly property string titleFamily: "Recitara Title"
    readonly property string uiFamily: "Recitara Sans"
    readonly property string bookFamily: "Recitara Book"

    // Letters, and what is as high as they are, follow the size the user has chosen. For the few
    // sizes that are not in this list, use this as well.
    function sized(pixels: real): int {
        return Math.round(pixels * Appearance.textScale);
    }

    readonly property int textS: sized(14)
    readonly property int textM: sized(16)
    readonly property int textL: sized(19)
    readonly property int textXl: sized(23)
    readonly property int text2xl: sized(30)
    readonly property int text3xl: sized(42)

    readonly property font small: Qt.font({
        family: uiFamily,
        pixelSize: textS
    })
    readonly property font smallStrong: Qt.font({
        family: uiFamily,
        pixelSize: textS,
        weight: Font.DemiBold
    })
    readonly property font body: Qt.font({
        family: uiFamily,
        pixelSize: textM
    })
    // Figures of the same width, for numbers that change while somebody looks. Words take a whole
    // font: setting `font.features` alone would lose the typeface.
    readonly property font numbers: Qt.font({
        family: uiFamily,
        pixelSize: textM,
        features: {
            "tnum": 1
        }
    })
    readonly property font strong: Qt.font({
        family: uiFamily,
        pixelSize: textM,
        weight: Font.DemiBold
    })
    readonly property font large: Qt.font({
        family: uiFamily,
        pixelSize: textL
    })
    readonly property font largeStrong: Qt.font({
        family: uiFamily,
        pixelSize: textL,
        weight: Font.DemiBold
    })
    readonly property font name: title(textL)       // of a person or a chapter
    readonly property font heading: title(textXl)
    readonly property font pageTitle: title(text2xl)
    readonly property font book: Qt.font({
        family: bookFamily,
        pixelSize: textL
    })
    readonly property font bookSmall: Qt.font({
        family: bookFamily,
        pixelSize: textM
    })

    function title(size: int): font {
        return Qt.font({
            family: titleFamily,
            pixelSize: size,
            weight: Font.DemiBold
        });
    }

    // Line heights, as a factor. Fonts bring generous lines of their own, so these go with
    // Text.ProportionalHeight and are smaller than the numbers a web designer would expect.
    readonly property real bookLine: 1.18

    // ---- space ----
    readonly property int gap1: 4
    readonly property int gap2: 8
    readonly property int gap3: 12
    readonly property int gap4: 16
    readonly property int gap5: 24
    readonly property int gap6: 32
    readonly property int gap7: 48
    readonly property int gap8: 72

    // ---- shape and size ----
    readonly property int round: 6          // things you press; paper has square corners
    readonly property int control: sized(40)       // height of buttons and fields
    readonly property int controlSmall: sized(32)
    readonly property int controlLarge: sized(48)
    readonly property int line: 1           // around things you can use
    readonly property int icon: sized(18)
    readonly property int pageWidth: 1312   // the widest a page gets that is not about a book

    // ---- motion ----
    readonly property bool still: Appearance.reducedMotion
    readonly property int quick: still ? 0 : 140
    readonly property int slow: still ? 0 : 400
}
