import QtQuick
import Recitara.Bridge
import Recitara.Ui

// What can be done with a line, or with words that are marked.
Menu {
    id: choices

    required property ScriptBridge bridge
    required property Navigation navigation

    readonly property bool marked: bridge.text.marked
    readonly property bool line: !marked && bridge.current !== ""

    MenuItem {
        visible: choices.line
        symbol: "play"
        text: "Hear the line"
        onTriggered: choices.bridge.hear(choices.bridge.current)
    }
    MenuItem {
        visible: choices.line
        symbol: "pencil"
        text: "Change the line…"
        onTriggered: choices.bridge.edit()
    }
    MenuItem {
        visible: choices.line && choices.bridge.yes !== ""
        symbol: "check"
        text: choices.bridge.yes
        onTriggered: choices.bridge.confirm()
    }
    MenuItem {
        visible: choices.line
        symbol: "users"
        text: "Somebody new says this…"
        onTriggered: choices.bridge.giveToNewcomer()
    }
    MenuItem {
        visible: choices.line || choices.marked
        symbol: "plus"
        text: "Add a sound here…"
        onTriggered: choices.bridge.newSound()
    }
    MenuItem {
        visible: choices.line && choices.bridge.voice !== ""
        symbol: "users"
        text: "Open the voice of " + choices.bridge.voice
        onTriggered: choices.navigation.openPart("cast", choices.bridge.voiceId)
    }
    MenuLine {
        visible: choices.line || choices.marked
        height: visible ? implicitHeight : 0
    }
    MenuItem {
        symbol: "copy"
        text: choices.marked ? "Copy" : "Copy the line"
        keys: StandardKey.Copy
        enabled: choices.line || choices.marked
        onTriggered: choices.bridge.copy()
    }
}
