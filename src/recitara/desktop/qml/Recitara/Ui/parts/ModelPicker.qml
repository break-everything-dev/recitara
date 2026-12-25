pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Who reads the book first: a language model, a person with a chat, or a set of rules. `bridge` is
// a ModelChoice.
Loaded {
    id: picker

    required property ModelChoice bridge
    required property Navigation navigation

    of: bridge
    what: "the language models"

    ColumnLayout {
        width: picker.width
        spacing: Theme.gap4

        Choice {
            Layout.fillWidth: true
            label: "Who reads the book first?"
            stacked: true
            options: picker.bridge.readers
            value: picker.bridge.provider
            onPicked: value => picker.bridge.chooseReader(value)
        }

        // The first thing to know about somebody else's computer.
        RowLayout {
            Layout.fillWidth: true
            visible: picker.bridge.textGoesTo !== ""
            spacing: Theme.gap2

            Icon {
                Layout.alignment: Qt.AlignTop
                name: "globe"
                color: Theme.wait
            }

            Words {
                Layout.fillWidth: true
                text: picker.bridge.textGoesTo
                font: Theme.strong
            }
        }

        Loader {
            Layout.fillWidth: true
            active: picker.bridge.hasAddress
            visible: active
            sourceComponent: OwnServer {
                label: "Address of the server"
                placeholder: "http://localhost:1234/v1"
                address: picker.bridge.address
                problem: picker.bridge.addressProblem
                onSaved: address => picker.bridge.saveAddress(address)
            }
        }

        SuggestField {
            id: model

            Layout.fillWidth: true
            visible: picker.bridge.hasModels
            label: "Model"
            hint: picker.bridge.aboutModel
            placeholder: picker.bridge.usualModel
            suggestions: picker.bridge.models
            editor.inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
            // A name counts once it is complete, that is when the field is left.
            onSettled: text => picker.bridge.chooseModel(text)
            onSuggested: text => picker.bridge.chooseModel(text)

            FieldValue {
                into: model
                value: picker.bridge.model
            }
        }

        // Asking tells the service that we are here, so it is left to a button.
        Button {
            visible: picker.bridge.canBeAsked !== ""
            size: "small"
            look: "quiet"
            symbol: "refresh-cw"
            text: "Ask " + picker.bridge.canBeAsked + " which models it has"
            busy: picker.bridge.asking
            onClicked: picker.bridge.askForModels()
        }

        Words {
            Layout.fillWidth: true
            visible: text !== ""
            text: picker.bridge.modelsProblem
            font: Theme.small
            color: Theme.stop
        }

        // Only a server of one's own has to be told: the services know what their models can do.
        TextField {
            id: context

            Layout.fillWidth: true
            visible: picker.bridge.hasAddress
            label: "Context size, in tokens"
            hint: picker.bridge.aboutContext
            error: picker.bridge.contextProblem
            placeholder: "The usual size"
            editor.inputMethodHints: Qt.ImhDigitsOnly
            onSettled: text => picker.bridge.saveContext(text)

            FieldValue {
                into: context
                value: picker.bridge.context
            }
        }

        RowLayout {
            Layout.fillWidth: true
            visible: picker.bridge.withoutKey !== ""
            spacing: Theme.gap3

            Words {
                Layout.fillWidth: true
                text: picker.bridge.withoutKey
                font: Theme.small
                color: Theme.soft
            }

            Button {
                size: "small"
                look: "quiet"
                symbol: "key-round"
                text: "Add a key"
                onClicked: picker.navigation.openSettings("keys")
            }
        }
    }
}
