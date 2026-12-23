"""A list for QML that changes row by row, so that focus, scrolling and animations survive."""

from collections.abc import Mapping, Sequence
from typing import Any

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, QObject, Qt

Row = Mapping[str, Any]
_NOWHERE = QModelIndex()


class Rows(QAbstractListModel):
    """Rows of named values. A delegate asks for them with ``required property``.

    ``key`` names the value by which a row is known again when the list changes.
    """

    def __init__(self, names: Sequence[str], key: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        assert key in names, "rows are known by one of their values"
        first = int(Qt.ItemDataRole.UserRole) + 1
        self._names = {first + n: name for n, name in enumerate(names)}
        self._key = key
        self._rows: list[Row] = []

    @property
    def rows(self) -> tuple[Row, ...]:
        """The rows as they are now."""
        return tuple(self._rows)

    def roleNames(self) -> dict[int, QByteArray]:  # noqa: N802
        """Tell QML the names of the values."""
        return {role: QByteArray(name.encode()) for role, name in self._names.items()}

    def rowCount(self, parent: QModelIndex = _NOWHERE) -> int:  # type: ignore[override]  # noqa: N802
        """Return how many rows there are."""
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index: QModelIndex, role: int = 0) -> Any:  # type: ignore[override]
        """Return one value of a row."""
        if not index.isValid() or role not in self._names:
            return None
        return self._rows[index.row()][self._names[role]]

    def show(self, rows: Sequence[Row]) -> None:
        """Change to these rows, touching only what differs."""
        wanted = [row[self._key] for row in rows]
        for at in reversed(range(len(self._rows))):
            if self._rows[at][self._key] not in wanted:
                self.beginRemoveRows(_NOWHERE, at, at)
                del self._rows[at]
                self.endRemoveRows()
        for at, row in enumerate(rows):
            found = next(
                (n for n in range(at, len(self._rows)) if self._rows[n][self._key] == wanted[at]),
                None,
            )
            if found is None:
                self.beginInsertRows(_NOWHERE, at, at)
                self._rows.insert(at, row)
                self.endInsertRows()
                continue
            if found != at:
                self.beginMoveRows(_NOWHERE, found, found, _NOWHERE, at)
                self._rows.insert(at, self._rows.pop(found))
                self.endMoveRows()
            if self._rows[at] != row:
                roles = [r for r, name in self._names.items() if self._rows[at][name] != row[name]]
                self._rows[at] = row
                self.dataChanged.emit(self.index(at), self.index(at), roles)
