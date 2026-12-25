import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Who somebody is: their name, what else they are called, and how large their part is.
Dialog {
    id: dialog

    required property CharacterBridge person
    property string part: ""

    function edit() {
        field.text = person.name;
        aliases.text = person.aliases;
        part = person.role;
        open();
        field.forceActiveFocus();
    }

    function save() {
        if (field.text.trim() === "")
            return;
        person.rename(field.text, aliases.text, part);
        close();
    }

    title: person.name

    TextField {
        id: field

        Layout.fillWidth: true
        label: "Name"
        error: text.trim() === "" ? "Everybody needs a name." : ""
        onAccepted: dialog.save()
    }

    TextArea {
        id: aliases

        Layout.fillWidth: true
        label: "Other names"
        hint: "One on each line: nicknames, titles, maiden names."
    }

    Select {
        Layout.fillWidth: true
        visible: !dialog.person.narrator
        label: "Part"
        hint: "Larger parts choose their voices first, so that the voices you hear most differ most. Whoever has a voice already keeps it."
        options: dialog.person.roles
        value: dialog.part
        onPicked: value => dialog.part = value
    }

    answers: [
        Button {
            text: "Cancel"
            look: "quiet"
            onClicked: dialog.close()
        },
        Button {
            text: "Save names"
            look: "solid"
            enabled: field.text.trim() !== ""
            onClicked: dialog.save()
        }
    ]
}
