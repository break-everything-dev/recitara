"""What the shelf and the spine need to know about a book, in values QML can use."""

from typing import Any

from recitara.desktop.model.cover import binding_for, split_title, title_size


def binding_of(title: str) -> dict[str, Any]:
    """Return the binding made for a title, for ``Cover.qml``."""
    binding = binding_for(title)
    short, subtitle = split_title(title)
    return {
        "ground": binding.cloth.ground.hex,
        "second": binding.cloth.second.hex,
        "mark": binding.mark.mark,
        "size": binding.mark.size,
        "right": binding.mark.right,
        "bottom": binding.mark.bottom,
        "title": short,
        "subtitle": subtitle,
        "titleSize": title_size(short),
    }
