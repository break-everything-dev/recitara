"""``Property`` as the type checker should see it.

The stubs of Qt for Python only allow classes as the type of a property, although names such as
``"QVariantMap"`` work and are what QML needs; and they lose the type of the value. At runtime
this is Qt's own ``Property``.
"""

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Generic, TypeVar

if TYPE_CHECKING:
    R = TypeVar("R")

    class _Value(Generic[R]):
        def __get__(self, instance: object, owner: type[object]) -> R: ...

    def Property(  # noqa: N802
        kind: type[object] | str, *, notify: object = None, constant: bool = False
    ) -> Callable[[Callable[[Any], R]], _Value[R]]:
        """Make a property that QML can read."""

else:
    from PySide6.QtCore import Property

__all__ = ["Property"]
