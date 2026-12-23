pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// One line to fill in, with its name above and help below.
FocusScope {
    id: field

    required property string label
    property bool labelHidden: false
    property string hint: ""
    property string error: ""
    property string symbol: ""
    property alias placeholder: input.placeholderText
    property alias editor: input
    property alias text: input.text
    // A search field can be emptied with a click or with Esc.
    property bool clearable: false
    // For keys and the like: nobody can read what is typed, and it cannot be copied.
    property bool secret: false
    // Words from the book are set in its own typeface.
    property bool fromBook: false

    // The user changed the text; it is not sent when a page sets it.
    signal edited(string text)
    signal accepted
    // The user is done with it: Enter, or on to something else.
    signal settled(string text)

    // Replaces the text and tells the page, as if it had been typed.
    function enter(text: string) {
        input.text = text;
        edited(text);
    }

    implicitWidth: column.implicitWidth
    implicitHeight: column.implicitHeight

    ColumnLayout {
        id: column

        width: parent.width
        spacing: Theme.gap1

        FieldLabel {
            text: field.labelHidden ? "" : field.label
        }

        T.TextField {
            id: input

            Layout.fillWidth: true
            implicitWidth: 200
            implicitHeight: Theme.control
            focus: true
            leftPadding: field.symbol === "" ? Theme.gap3 : 2 * Theme.gap3 + Theme.icon - 2
            rightPadding: clear.visible ? Theme.control : Theme.gap3
            font: field.fromBook ? Theme.bookSmall : Theme.body
            color: Theme.ink
            placeholderTextColor: Theme.soft
            selectionColor: Theme.selection
            selectedTextColor: Theme.ink
            selectByMouse: true
            verticalAlignment: TextInput.AlignVCenter
            echoMode: field.secret ? TextInput.Password : TextInput.Normal
            opacity: enabled ? 1 : 0.5
            Accessible.name: field.label
            Accessible.description: field.error !== "" ? field.error : field.hint
            onTextEdited: field.edited(text)
            onAccepted: field.accepted()
            onEditingFinished: field.settled(text)
            // Words that are too long for the field begin at their beginning.
            onTextChanged: if (!activeFocus)
                cursorPosition = 0
            Keys.onEscapePressed: event => {
                if (field.clearable && text !== "")
                    field.enter("");
                else
                    event.accepted = false;
            }

            Words {
                x: input.leftPadding
                width: input.width - input.leftPadding - input.rightPadding
                anchors.verticalCenter: parent.verticalCenter
                visible: input.text === "" && input.preeditText === ""
                text: input.placeholderText
                font: input.font
                color: input.placeholderTextColor
                wrapMode: Text.NoWrap
                elide: Text.ElideRight
                Accessible.ignored: true
            }

            Icon {
                x: Theme.gap3
                anchors.verticalCenter: parent.verticalCenter
                name: field.symbol
                color: Theme.soft
            }

            IconButton {
                id: clear

                anchors.right: parent.right
                anchors.rightMargin: 4
                anchors.verticalCenter: parent.verticalCenter
                visible: field.clearable && input.text !== ""
                small: true
                label: "Clear"
                symbol: "x"
                color: Theme.soft
                focusPolicy: Qt.NoFocus
                onClicked: field.enter("")
            }

            background: FieldFrame {
                focused: input.activeFocus
                wrong: field.error !== ""
                pointed: input.hovered
            }

            EditMenu {
                editor: input
            }
        }

        FieldHelp {
            hint: field.hint
            error: field.error
        }
    }
}
