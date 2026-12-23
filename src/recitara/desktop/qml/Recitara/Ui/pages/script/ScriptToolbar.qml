import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Above the script: which chapter, what there is to check, and how words are said.
Rectangle {
    id: toolbar

    required property ScriptBridge bridge

    readonly property ScriptContents contents: bridge.contents
    readonly property bool tight: width < 860

    // A line was looked for with the mouse. The keys that settle it work in the text.
    signal stepped

    function _step(direction: int, byKeyboard: bool) {
        bridge.stepToCheck(direction, true);
        if (!byKeyboard)
            stepped();
    }

    implicitHeight: Theme.control + 2 * Theme.gap3
    color: Theme.desk

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: toolbar.tight ? Theme.gap3 : Theme.gap6 - Theme.gap4
        anchors.rightMargin: toolbar.tight ? Theme.gap3 : Theme.gap6
        spacing: 0

        IconButton {
            label: "Previous chapter"
            symbol: "chevron-left"
            enabled: toolbar.contents.previousChapter !== ""
            onClicked: toolbar.contents.openChapter(toolbar.contents.previousChapter)
        }

        Select {
            Layout.fillWidth: true
            Layout.maximumWidth: Theme.sized(240)
            label: "Chapter"
            labelHidden: true
            options: toolbar.contents.chapters
            value: toolbar.contents.chapter
            onPicked: value => toolbar.contents.openChapter(value)
        }

        IconButton {
            label: "Next chapter"
            symbol: "chevron-right"
            enabled: toolbar.contents.nextChapter !== ""
            onClicked: toolbar.contents.openChapter(toolbar.contents.nextChapter)
        }

        Rectangle {
            Layout.leftMargin: toolbar.tight ? Theme.gap2 : Theme.gap5
            implicitWidth: checks.implicitWidth + Theme.gap4
            implicitHeight: Theme.control
            visible: toolbar.contents.toCheck > 0
            radius: Theme.round
            color: Theme.waitTint

            RowLayout {
                id: checks

                x: Theme.gap4
                height: parent.height
                spacing: Theme.gap1

                Words {
                    text: toolbar.contents.checks
                    font: Theme.strong
                    wrapMode: Text.NoWrap
                }

                IconButton {
                    label: "Previous line to check"
                    focusPolicy: Qt.TabFocus
                    symbol: "chevron-left"
                    onClicked: toolbar._step(-1, visualFocus)
                }

                IconButton {
                    label: "Next line to check"
                    focusPolicy: Qt.TabFocus
                    symbol: "chevron-right"
                    onClicked: toolbar._step(1, visualFocus)
                }
            }
        }

        Words {
            Layout.leftMargin: toolbar.tight ? Theme.gap2 : Theme.gap5
            Layout.fillWidth: true
            Layout.maximumWidth: implicitWidth + 1
            visible: toolbar.bridge.set && toolbar.contents.toCheck === 0
            text: toolbar.contents.checks
            color: Theme.soft
            wrapMode: Text.NoWrap
            elide: Text.ElideRight
        }

        Button {
            Layout.leftMargin: Theme.gap3
            visible: toolbar.bridge.set && toolbar.contents.toCheck === 0 && toolbar.contents.checkNext.chapter !== undefined
            size: "small"
            text: toolbar.contents.checkNext.text ?? ""
            onClicked: toolbar.contents.openChapter(toolbar.contents.checkNext.chapter)
        }

        Item {
            Layout.fillWidth: true
        }

        Button {
            visible: !toolbar.tight
            size: "small"
            look: "quiet"
            symbol: "mic-vocal"
            text: "Pronunciation"
            onClicked: said.open()
        }

        IconButton {
            visible: toolbar.tight
            label: "Pronunciation"
            symbol: "mic-vocal"
            onClicked: said.open()
        }

        IconButton {
            label: "Keys you can use here"
            symbol: "keyboard"
            onClicked: help.open()
        }
    }

    UnusualWords {
        id: said

        bridge: toolbar.bridge.words
    }

    ScriptKeys {
        id: help
    }
}
