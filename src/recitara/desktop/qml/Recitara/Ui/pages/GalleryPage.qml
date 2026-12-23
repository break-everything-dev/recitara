pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Every control in every state, on paper and on the desk.
Rectangle {
    id: gallery

    required property GalleryBridge bridge

    property string theme: "light"
    property bool on: true
    property real level: 0.35

    readonly property var themes: [
        {
            value: "system",
            text: "Like the system"
        },
        {
            value: "light",
            text: "Light"
        },
        {
            value: "dark",
            text: "Dark"
        },
        {
            value: "none",
            text: "Not possible",
            disabled: true
        }
    ]
    readonly property var speeds: [
        {
            value: 1,
            text: "Normal voice"
        },
        {
            value: 2,
            text: "Softly",
            hint: "For secrets and for nights"
        },
        {
            value: 3,
            text: "Whispered"
        },
        {
            value: 4,
            text: "Shouted",
            disabled: true
        }
    ]

    component Sheet: Rectangle {
        id: sheet

        property string title
        default property alias content: inner.data

        Layout.fillWidth: true
        Layout.alignment: Qt.AlignTop
        implicitHeight: inner.implicitHeight + 2 * Theme.gap5
        color: Theme.page

        ColumnLayout {
            id: inner

            x: Theme.gap5
            y: Theme.gap5
            width: parent.width - 2 * Theme.gap5
            spacing: Theme.gap4

            Heading {
                Layout.fillWidth: true
                text: sheet.title
            }
        }
    }

    color: Theme.desk

    Scroll {
        id: scroll

        anchors.fill: parent

        GridLayout {
            x: Theme.gap6
            y: Theme.gap6
            width: scroll.width - 2 * Theme.gap6
            columns: scroll.width < 1000 ? 1 : 2
            columnSpacing: Theme.gap5
            rowSpacing: Theme.gap5
            uniformCellWidths: true

            Sheet {
                title: "Buttons"

                Flow {
                    Layout.fillWidth: true
                    spacing: Theme.gap2

                    Button {
                        look: "go"
                        symbol: "play"
                        text: "Record"
                    }
                    Button {
                        look: "solid"
                        text: "Save this cast"
                    }
                    Button {
                        symbol: "download"
                        text: "Get it"
                    }
                    Button {
                        look: "quiet"
                        symbol: "plus"
                        text: "Add another change"
                    }
                    Button {
                        text: "Not now"
                        enabled: false
                    }
                    Button {
                        look: "go"
                        busy: true
                        text: "Recording"
                    }
                }

                Flow {
                    Layout.fillWidth: true
                    spacing: Theme.gap2

                    Button {
                        size: "small"
                        look: "go"
                        text: "Hear it"
                    }
                    Button {
                        size: "small"
                        symbol: "check"
                        text: "Sounds fine"
                    }
                    Button {
                        size: "large"
                        look: "solid"
                        symbol: "plus"
                        text: "New audiobook"
                    }
                    IconButton {
                        label: "Settings"
                        symbol: "settings"
                    }
                    IconButton {
                        small: true
                        label: "Change"
                        symbol: "pencil"
                    }
                    IconButton {
                        label: "Not possible"
                        symbol: "trash"
                        enabled: false
                    }
                }

                RowLayout {
                    spacing: Theme.gap3

                    PlayButton {
                        size: "small"
                        what: "a line"
                    }
                    PlayButton {
                        what: "Mrs. Umney"
                    }
                    PlayButton {
                        what: "Mrs. Umney"
                        sound: "loading"
                    }
                    PlayButton {
                        what: "Mrs. Umney"
                        sound: "playing"
                    }
                    PlayButton {
                        size: "large"
                        what: "Chapter I"
                    }
                    PlayButton {
                        text: "Hear it"
                        what: "the narrator"
                    }
                }

                RowLayout {
                    Link {
                        text: "Change the format"
                    }
                    Item {
                        Layout.fillWidth: true
                    }
                    Button {
                        id: opener

                        symbol: "ellipsis"
                        text: "A menu"
                        onClicked: menu.openUnder(opener)

                        Menu {
                            id: menu

                            MenuItem {
                                symbol: "book-open"
                                text: "Open the text"
                            }
                            MenuItem {
                                symbol: "copy"
                                text: "Copy"
                                keys: StandardKey.Copy
                            }
                            MenuItem {
                                checkable: true
                                checked: true
                                text: "Show the notes"
                            }
                            MenuLine {}
                            MenuItem {
                                symbol: "trash"
                                text: "Move to the trash…"
                            }
                        }
                    }
                    Button {
                        text: "A dialog"
                        onClicked: dialog.open()
                    }
                }
            }

            Sheet {
                title: "Fields"

                TextField {
                    Layout.fillWidth: true
                    label: "Title"
                    text: "The Canterville Ghost"
                    hint: "As it should stand on the cover."
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.gap4

                    SearchField {
                        Layout.fillWidth: true
                        label: "Find a character"
                        placeholder: "Name"
                    }
                    Select {
                        Layout.preferredWidth: 180
                        label: "Show"
                        options: gallery.speeds
                        value: 2
                    }
                }
                TextField {
                    Layout.fillWidth: true
                    label: "Chapter pattern"
                    text: "^(Letter"
                    error: "This pattern is not complete yet. Check brackets and backslashes."
                }
                TextArea {
                    Layout.fillWidth: true
                    label: "Words to speak"
                    placeholder: "A line of their own from the book"
                    fromBook: true
                }
                SuggestField {
                    Layout.fillWidth: true
                    label: "Model"
                    placeholder: "The usual one"
                    suggestions: ["Small", "Middle", "Large"]
                }
                TextField {
                    Layout.fillWidth: true
                    label: "Key"
                    secret: true
                    text: "never shown"
                }
                TextField {
                    Layout.fillWidth: true
                    label: "Cannot be changed now"
                    text: "While a recording is running"
                    enabled: false
                }
            }

            Sheet {
                title: "Choices"

                Choice {
                    Layout.fillWidth: true
                    label: "Colours"
                    options: gallery.themes
                    value: gallery.theme
                    onPicked: value => gallery.theme = value
                }
                Choice {
                    Layout.fillWidth: true
                    label: "When I close the window"
                    stacked: true
                    optionWidth: 200
                    options: [
                        {
                            value: "keep",
                            text: "Keep running",
                            hint: "The window is back at once when you need it."
                        },
                        {
                            value: "quit",
                            text: "Quit",
                            hint: "If that would stop a recording, you are asked first."
                        }
                    ]
                    value: "keep"
                }
                Row {
                    spacing: Theme.gap5

                    Radio {
                        text: "Kokoro"
                        on: gallery.on
                        onChosen: gallery.on = true
                    }
                    Radio {
                        text: "Piper"
                        on: !gallery.on
                        onChosen: gallery.on = false
                    }
                    Radio {
                        text: "Not ready"
                        enabled: false
                    }
                    Badge {
                        strong: true
                        text: "Recommended"
                    }
                    Badge {
                        text: "Tested"
                    }
                }
                Row {
                    spacing: 6

                    Chip {
                        text: "warm"
                        on: true
                    }
                    Chip {
                        text: "dark"
                    }
                    Chip {
                        text: "shrill"
                        enabled: false
                    }
                }
                Switch {
                    Layout.fillWidth: true
                    label: "Sounds between the words"
                    hint: "Rain, doors and footsteps that the book mentions."
                    on: gallery.on
                    onToggled: on => gallery.on = on
                }
                Switch {
                    label: "Not possible"
                    enabled: false
                }
                CheckBox {
                    Layout.fillWidth: true
                    text: "MP3, one file for each chapter"
                    hint: "Plays everywhere."
                    on: gallery.on
                    onChosen: on => gallery.on = on
                }
                CheckBox {
                    text: "FLAC, without any loss"
                }
                CheckBox {
                    text: "The last one that is ticked has to stay"
                    on: true
                    fixed: true
                }
                Slider {
                    Layout.fillWidth: true
                    label: "How loud"
                    words: Math.round(moving * 100) + " %"
                    value: gallery.level
                    low: "Barely there"
                    high: "Loud"
                    onSettled: value => gallery.level = value
                }
            }

            Sheet {
                title: "How we know"

                Row {
                    spacing: Theme.gap5

                    Marked {
                        text: "From the book"
                        basis: "documented"
                        font: Theme.small
                    }
                    Marked {
                        text: "Inferred"
                        basis: "inferred"
                        font: Theme.small
                    }
                    Marked {
                        text: "Your choice"
                        basis: "user"
                        font: Theme.small
                    }
                    Marked {
                        text: "Not stated"
                        basis: "default"
                        font: Theme.small
                    }
                }
                Phrases {
                    Layout.fillWidth: true
                    phrases: [
                        {
                            text: "A man’s voice",
                            basis: "documented"
                        },
                        {
                            text: "about 78",
                            basis: "inferred"
                        },
                        {
                            text: "very low",
                            basis: "user"
                        },
                        {
                            text: "hollow and creaky",
                            basis: "documented"
                        },
                        {
                            text: "unhurried",
                            basis: "inferred"
                        },
                        {
                            text: "British English",
                            basis: "inferred"
                        }
                    ]
                    more: "Changes in the course of the book."
                }
                RowLayout {
                    spacing: Theme.gap5

                    Repeater {
                        model: ["documented", "inferred", "user", "default"]

                        BasisLabel {
                            required property string modelData

                            basis: modelData
                        }
                    }
                }
                Evidence {
                    Layout.fillWidth: true
                    basis: "documented"
                    quotes: [
                        {
                            text: "a hollow voice, like the wind in a chimney",
                            place: "Chapter IV, line 312"
                        }
                    ]
                }
                Disclosure {
                    Layout.fillWidth: true
                    label: "Single files, and where they are"
                    open: true

                    Paragraph {
                        Layout.fillWidth: true
                        text: "Something most people do not need to see. It runs over two lines here, so that the distance between them shows."
                    }
                }
            }

            Sheet {
                title: "What happens"

                JobStatus {
                    Layout.fillWidth: true
                    work: "Recording"
                    detail: "Chapter II: “I have no wish to be told”"
                    timeLeft: "42 %, about 5 min left"
                    share: 0.42
                }
                SeekBar {
                    Layout.fillWidth: true
                    Layout.topMargin: Theme.gap3
                    label: "Position in the chapter"
                    at: gallery.level * 600
                    duration: 600
                    flags: [120, 431]
                    clock: moment => Math.floor(moment / 60) + " min of 10"
                    onSought: moment => gallery.level = moment / 600
                }
                Lines {
                    Layout.fillWidth: true
                    label: "Files"
                    most: 90
                    rows: ["Chapter 1.txt", "Chapter 2.txt", "Chapter 3.txt"]
                    delegate: LineOfTwo {
                        required property string modelData

                        text: modelData
                        aside: "12 kB"
                    }
                }
                Item {
                    Layout.fillWidth: true
                    implicitHeight: 56

                    DashedFrame {
                        anchors.fill: parent
                    }

                    Words {
                        anchors.centerIn: parent
                        text: "Something can be put here"
                    }
                }
                Progress {
                    Layout.fillWidth: true
                    label: "Recording"
                    value: 0.42
                }
                Progress {
                    Layout.fillWidth: true
                    label: "Installing"
                    unknown: true
                }
                Loading {
                    what: "your books"
                }
                Problem {
                    Layout.fillWidth: true
                    title: "It stopped"
                    text: "The disk is full. Free some space and start again: finished work is kept."
                    action: "Try again"
                }
                Problem {
                    Layout.fillWidth: true
                    waits: true
                    text: "Chapter 9 is more than three times as long as most others. Perhaps a heading was missed."
                }
                RowLayout {
                    Button {
                        text: "Confirm something"
                        onClicked: gallery.bridge.tell(false)
                    }
                    Button {
                        text: "Report a problem"
                        onClicked: gallery.bridge.tell(true)
                    }
                }
            }

            Sheet {
                title: "A page of the book"

                Prose {
                    Layout.fillWidth: true
                    Layout.maximumWidth: 560
                    text: gallery.bridge.prose
                    viewHeight: 900
                    onPressed: line => text.mark(line)
                    onReached: line => text.mark(line)
                }
            }

            Sheet {
                title: "Rows and voices"

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0

                    Repeater {
                        model: [["Chapter I", "10 min, 2 lines to hear"], ["Chapter II", "8 min"], ["Chapter III", "4 min"]]

                        ListRow {
                            id: row

                            required property int index
                            required property var modelData

                            Layout.fillWidth: true
                            label: modelData[0]
                            current: index === 1

                            Column {
                                spacing: 2

                                Words {
                                    text: row.modelData[0]
                                    font: Theme.strong
                                }
                                Words {
                                    text: row.modelData[1]
                                    font: Theme.small
                                    color: Theme.soft
                                }
                            }
                        }
                    }
                }
                Flow {
                    Layout.fillWidth: true
                    spacing: Theme.gap2

                    Repeater {
                        model: [28, 250, 150, 318, 85, 195, 355, 278, 120, 55, 220, 300]

                        Rectangle {
                            id: pen

                            required property int modelData

                            width: name.implicitWidth + 12
                            height: name.implicitHeight + 4
                            color: Theme.voiceTint(modelData)

                            Words {
                                id: name

                                anchors.centerIn: parent
                                text: "Voice"
                                font: Theme.name
                                color: Theme.voiceInk(pen.modelData)
                            }
                            Rectangle {
                                anchors.bottom: parent.bottom
                                width: parent.width
                                height: 2
                                color: Theme.voiceEdge(pen.modelData)
                            }
                        }
                    }
                }
                Words {
                    Layout.fillWidth: true
                    text: "“I bid you welcome to Canterville Chase.” Following her, they passed through the fine Tudor hall into the library, a long, low room, panelled in black oak."
                    font: Theme.book
                    lineHeight: Theme.bookLine
                }
            }

            Flow {
                Layout.fillWidth: true
                Layout.columnSpan: parent.columns
                spacing: Theme.gap5

                Repeater {
                    model: gallery.bridge.covers

                    Cover {
                        required property var modelData

                        width: 150
                        binding: modelData.binding
                        author: modelData.author
                    }
                }
                Repeater {
                    model: gallery.bridge.covers

                    Cover {
                        required property var modelData

                        width: 40
                        binding: modelData.binding
                    }
                }
            }

            Flow {
                Layout.fillWidth: true
                Layout.columnSpan: parent.columns
                Layout.bottomMargin: Theme.gap6
                spacing: Theme.gap4

                Repeater {
                    model: Object.keys(Icons.paths)

                    Icon {
                        required property string modelData

                        name: modelData
                        size: 24
                    }
                }
            }
        }
    }

    ConfirmDialog {
        id: dialog

        title: "Move to the trash?"
        text: "“Emma”, its cast and its recordings go to Recitara’s trash folder. Files you saved elsewhere stay where they are."
        yes: "Move to the trash"
        no: "Keep it"
    }

    NoticeStack {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: Theme.gap4
        notices: gallery.bridge.notices
    }
}
