import QtQuick
import Recitara.Ui

// The place of a row in a LongList. What is in it, its `sourceComponent`, is made when it comes
// near the view.
Loader {
    id: place

    required property int index
    required property LongList within

    // How high it was when the rows last found their places; 0 if it has not been made yet.
    property real known: 0

    width: parent?.width ?? 0
    height: implicitHeight > 0 ? implicitHeight : known > 0 ? known : within.guess
    // Whoever has the keyboard keeps it, however far the page is scrolled.
    active: index === within.current || focus || (index >= within.first && index <= within.last)
    onActiveFocusChanged: if (activeFocus && (index < within.topmost || index > within.lowest))
        within.reveal(index)
}
