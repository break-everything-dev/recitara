import QtQuick
import Recitara.Ui

// A title. `level` 1 is the page, 2 a part of it.
Words {
    property int level: 2

    font: level === 1 ? Theme.pageTitle : Theme.name
    lineHeight: 0.95
    Accessible.role: Accessible.Heading
}
