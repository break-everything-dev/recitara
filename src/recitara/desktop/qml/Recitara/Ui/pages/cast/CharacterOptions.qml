pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// What should happen to this voice later, and who this really is.
ColumnLayout {
    id: part

    required property CastBridge bridge

    readonly property CharacterBridge person: bridge.person

    spacing: Theme.gap4

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 1
        color: Theme.hair
    }

    Heading {
        Layout.fillWidth: true
        text: "Keeping this voice"
        font: Theme.title(Theme.sized(17))
    }

    Switch {
        Layout.fillWidth: true
        label: "Lock this voice"
        hint: "Nothing changes it but you, not even another reading."
        on: part.person.locked
        onToggled: on => part.person.setLocked(on)
    }

    Switch {
        Layout.fillWidth: true
        label: "Use this voice in the next book of the series"
        hint: "Switched off, the character comes along but gets a new voice."
        on: part.person.reused
        onToggled: on => part.person.setReused(on)
    }

    Select {
        Layout.fillWidth: true
        visible: part.person.narrator
        label: "The story is told by"
        hint: "If somebody in the book says “I”, the narration can have their voice."
        options: part.bridge.tellers
        value: part.bridge.teller
        onPicked: value => part.bridge.setTeller(value)
    }

    MergeBox {
        Layout.fillWidth: true
        visible: !part.person.narrator
        name: part.person.name
        others: part.bridge.others
        busy: part.bridge.busy === "merge"
        onMerged: keep => part.bridge.merge(keep)
    }
}
