pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Bridge
import Recitara.Ui

// The licence of everything this installation is made of: a list, and next to it the text.
Dialog {
    id: dialog

    required property AboutBridge bridge
    property string shown: "Recitara"

    title: "Licences"
    wide: 960
    onAboutToShow: bridge.findLicences()

    Loading {
        visible: dialog.bridge.busy === "licences"
        what: "the licences"
    }

    RowLayout {
        Layout.fillWidth: true
        visible: parts.count > 0
        spacing: Theme.gap4

        Scroll {
            Layout.preferredWidth: 248
            implicitHeight: Math.max(240, (dialog.parent?.height ?? 600) - 200)

            Column {
                width: parent.width - Theme.gap3

                Repeater {
                    id: parts

                    model: dialog.bridge.licences

                    ListRow {
                        id: part

                        required property string name
                        required property string version
                        required property string licence
                        required property string use

                        width: parent?.width ?? 0
                        verticalPadding: Theme.gap2
                        label: name + ", " + licence
                        current: name === dialog.shown
                        reachable: current
                        onClicked: dialog.shown = name
                        onArrived: dialog.shown = name

                        Column {
                            width: parent.width

                            Words {
                                width: parent.width
                                text: part.name + (part.version !== "" ? " " + part.version : "")
                                font: Theme.strong
                                Accessible.ignored: true
                            }

                            Words {
                                width: parent.width
                                text: part.licence !== "" ? part.licence : "See the text"
                                font: Theme.small
                                color: Theme.soft
                                maximumLineCount: 2
                                elide: Text.ElideRight
                                Accessible.ignored: true
                            }
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: Theme.well

            Scroll {
                id: scroll

                anchors.fill: parent
                anchors.leftMargin: Theme.gap4

                T.TextArea {
                    id: text

                    width: scroll.width - Theme.gap4
                    implicitHeight: contentHeight + topPadding + bottomPadding
                    topPadding: Theme.gap4
                    bottomPadding: Theme.gap4
                    readOnly: true
                    selectByMouse: true
                    textFormat: TextEdit.PlainText
                    wrapMode: TextEdit.Wrap
                    font: Theme.small
                    color: Theme.ink
                    selectionColor: Theme.selection
                    selectedTextColor: Theme.ink
                    text: parts.count > 0 ? dialog.bridge.licenceText(dialog.shown) : ""
                    Accessible.name: "Licence of " + dialog.shown
                    onTextChanged: scroll.toTop()

                    EditMenu {
                        editor: text
                    }
                }
            }
        }
    }
}
