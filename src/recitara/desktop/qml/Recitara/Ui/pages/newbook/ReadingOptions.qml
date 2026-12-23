pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The chosen files, and how they shall be read.
ColumnLayout {
    id: form

    required property NewBookBridge bridge

    readonly property bool busy: bridge.busy === "add"

    spacing: Theme.gap4

    Lines {
        Layout.fillWidth: true
        // Its scroll bar lies beside it.
        Layout.rightMargin: -Theme.gap3
        label: "Chosen files"
        most: 256
        rows: form.bridge.files
        delegate: LineOfTwo {
            required property string name
            required property string size

            text: name
            aside: size
        }
    }

    Words {
        Layout.fillWidth: true
        visible: text !== ""
        text: form.bridge.ignored
        color: Theme.soft
    }

    GridLayout {
        Layout.fillWidth: true
        columns: form.width < 460 ? 1 : 2
        columnSpacing: Theme.gap4
        rowSpacing: Theme.gap4

        TextField {
            id: title

            Layout.fillWidth: true
            Layout.preferredWidth: 1
            focus: true
            label: "Title"
            placeholder: "Taken from the book"
            onEdited: text => form.bridge.setOption("title", text)
            onAccepted: form.bridge.add()

            FieldValue {
                into: title
                value: form.bridge.options.title
            }
        }

        TextField {
            id: author

            Layout.fillWidth: true
            Layout.preferredWidth: 1
            label: "Author"
            placeholder: "Taken from the book"
            onEdited: text => form.bridge.setOption("author", text)
            onAccepted: form.bridge.add()

            FieldValue {
                into: author
                value: form.bridge.options.author
            }
        }
    }

    Disclosure {
        Layout.fillWidth: true
        label: "Chapters, footnotes and captions"

        TextField {
            id: pattern

            Layout.fillWidth: true
            label: "Chapters begin with"
            placeholder: "Found automatically"
            hint: "Only for books whose chapters are not recognised. A regular expression for the heading line, such as ^Letter \\d+ or ^[IVX]+\\."
            error: form.bridge.patternError
            editor.inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
            onEdited: text => form.bridge.setOption("chapter_pattern", text)
            onAccepted: form.bridge.add()

            FieldValue {
                into: pattern
                value: form.bridge.options.chapter_pattern
            }
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: preview.implicitHeight + 2 * Theme.gap3
            visible: form.bridge.patternFinds !== ""
            color: Theme.well

            ColumnLayout {
                id: preview

                x: Theme.gap4
                y: Theme.gap3
                width: parent.width - 2 * Theme.gap4
                spacing: Theme.gap2

                Words {
                    Layout.fillWidth: true
                    text: form.bridge.patternFinds
                    font: Theme.strong
                }

                Lines {
                    Layout.fillWidth: true
                    label: "Headings that were found"
                    most: 192
                    rows: form.bridge.headings
                    delegate: LineOfTwo {
                        required property string line
                        required text

                        aside: line
                        asideFirst: true
                    }
                }
            }
        }

        Switch {
            Layout.fillWidth: true
            label: "Read footnotes aloud"
            hint: "They are read where the page has them."
            on: form.bridge.options.read_footnotes
            onToggled: on => form.bridge.setOption("read_footnotes", on)
        }

        Switch {
            Layout.fillWidth: true
            label: "Read captions of pictures aloud"
            on: form.bridge.options.read_captions
            onToggled: on => form.bridge.setOption("read_captions", on)
        }
    }

    Problem {
        Layout.fillWidth: true
        visible: form.bridge.failure !== ""
        title: "This book could not be added"
        text: form.bridge.failure
    }

    Flow {
        Layout.fillWidth: true
        Layout.topMargin: Theme.gap2
        spacing: Theme.gap2

        Button {
            look: "solid"
            text: form.busy ? "Opening the book…" : "Add to the library"
            busy: form.busy
            onClicked: form.bridge.add()
        }

        Button {
            look: "quiet"
            text: "Choose something else"
            enabled: !form.busy
            onClicked: form.bridge.startOver()
        }
    }
}
