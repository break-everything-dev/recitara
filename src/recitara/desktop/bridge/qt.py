"""Two decorators of Qt for Python as the type checker should see them.

Its stubs only allow classes as the type of a ``Property``, although names such as
``"QVariantMap"`` work and are what QML needs; they lose the type of the value; and they do not
know that ``QmlUncreatable`` takes a reason. At runtime these are Qt's own.
"""

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Generic, TypeVar

if TYPE_CHECKING:
    R = TypeVar("R")
    C = TypeVar("C", bound=type[object])

    class _Value(Generic[R]):
        def __get__(self, instance: object, owner: type[object]) -> R: ...

    def Property(  # noqa: N802
        kind: type[object] | str, *, notify: object = None, constant: bool = False
    ) -> Callable[[Callable[[Any], R]], _Value[R]]:
        """Make a property that QML can read."""

    def QmlUncreatable(reason: str) -> Callable[[C], C]:  # noqa: N802
        """Let QML know a type, but not make one."""

else:
    from PySide6.QtCore import Property
    from PySide6.QtQml import QmlUncreatable

__all__ = ["Property", "QmlUncreatable"]
