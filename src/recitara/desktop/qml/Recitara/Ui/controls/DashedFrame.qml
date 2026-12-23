import QtQuick
import Recitara.Ui

// The outline of a place where something can be put.
Drawing {
    id: frame

    property color color: Theme.edge

    Accessible.ignored: true

    path: {
        const r = Theme.round;
        const right = width - 1;
        const bottom = height - 1;
        const turnTo = (x, y) => `A${r} ${r} 0 0 1 ${x} ${y}`;
        const top = `M${1 + r} 1H${right - r}` + turnTo(right, 1 + r);
        const down = `V${bottom - r}` + turnTo(right - r, bottom);
        const back = `H${1 + r}` + turnTo(1, bottom - r);
        return top + down + back + `V${1 + r}` + turnTo(1 + r, 1) + "Z";
    }
    stroke: color
    thickness: 2
    dashes: [3, 2]
}
