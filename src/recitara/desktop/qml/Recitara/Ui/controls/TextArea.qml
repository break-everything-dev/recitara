import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// Several lines to fill in. It grows with its text up to `maximumLines`, then it scrolls.
FocusScope {
    id: field

    required property string label
    property bool labelHidden: false
    property string hint: ""
    property string error: ""
    property alias placeholder: placeholder.text
    property alias editor: input
    property alias text: input.text
    property bool fromBook: false
    property int minimumLines: 3
    property int maximumLines: 12

    signal edited(string text)
    signal settled(string text)

    implicitWidth: column.implicitWidth
    implicitHeight: column.implicitHeight

    ColumnLayout {
        id: column

        width: parent.width
        spacing: Theme.gap1

        FieldLabel {
            text: field.labelHidden ? "" : field.label
        }

        FieldFrame {
            Layout.fillWidth: true
            implicitWidth: 200
            implicitHeight: Math.ceil(Math.max(field.minimumLines * metrics.height, Math.min(input.implicitHeight, field.maximumLines * metrics.height))) + 2 * Theme.gap2
            focused: input.activeFocus
            wrong: field.error !== ""
            pointed: pointer.hovered
            opacity: field.enabled ? 1 : 0.5

            FontMetrics {
                id: metrics

                font: input.font
            }

            HoverHandler {
                id: pointer

                cursorShape: Qt.IBeamCursor
            }

            Scroll {
                id: view

                anchors.fill: parent
                anchors.topMargin: Theme.gap2
                anchors.bottomMargin: Theme.gap2
                anchors.leftMargin: Theme.gap3
                anchors.rightMargin: 3

                T.TextArea {
                    id: input

                    // Follows the cursor while somebody types below the edge.
                    readonly property rect at: cursorRectangle

                    width: view.width - Theme.gap3
                    height: Math.max(implicitHeight, view.height)
                    implicitHeight: contentHeight
                    focus: true
                    font: field.fromBook ? Theme.bookSmall : Theme.body
                    color: Theme.ink
                    selectionColor: Theme.selection
                    selectedTextColor: Theme.ink
                    selectByMouse: true
                    wrapMode: TextEdit.Wrap
                    textFormat: TextEdit.PlainText
                    // Tab goes on to the next field, as everywhere else in the window.
                    KeyNavigation.priority: KeyNavigation.BeforeItem
                    Accessible.name: field.label
                    Accessible.description: field.error !== "" ? field.error : field.hint
                    onAtChanged: {
                        if (activeFocus && at.y + at.height > view.contentY + view.height)
                            view.contentY = at.y + at.height - view.height;
                        else if (activeFocus && at.y < view.contentY)
                            view.contentY = at.y;
                    }
                    onActiveFocusChanged: if (!activeFocus)
                        field.settled(text)
                    onTextChanged: if (activeFocus)
                        field.edited(text)
                    Keys.onTabPressed: nextItemInFocusChain(true).forceActiveFocus(Qt.TabFocusReason)
                    Keys.onBacktabPressed: nextItemInFocusChain(false).forceActiveFocus(Qt.BacktabFocusReason)

                    Words {
                        id: placeholder

                        width: parent.width
                        visible: input.text === "" && input.preeditText === ""
                        font: input.font
                        color: Theme.soft
                        Accessible.ignored: true
                    }

                    EditMenu {
                        editor: input
                    }
                }
            }
        }

        FieldHelp {
            hint: field.hint
            error: field.error
        }
    }
}
