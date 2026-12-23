import QtQuick

// Puts what the page says into a TextField or a TextArea, and leaves alone what is being typed.
// Once the user is done, the page answers `settled`, and the field shows what it says then: a
// change that was refused or meant nothing goes away by itself.
//
// A plain binding would break at the first letter. A Binding would write its value again whenever
// anything around it changes, over whatever somebody is just typing.
Item {
    id: keeper

    required property var into
    required property string value

    function put() {
        if (into.text !== value)
            into.text = value;
    }

    visible: false
    onValueChanged: put()
    Component.onCompleted: put()

    Connections {
        target: keeper.into

        function onSettled() {
            // After the page has heard of it, too.
            Qt.callLater(keeper.put);
        }
    }
}
